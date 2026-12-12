"""Run NeonClipping on signed, time-limited requests from the approval Worker."""
import base64
from collections.abc import Iterable
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
from itertools import islice
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import threading
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode

from cryptography.hazmat.primitives.serialization import load_pem_public_key
from yt_dlp import YoutubeDL
from short_render import live_evidence, render_live

ROOT = Path(__file__).resolve().parent
ORIGIN = "https://daily-video-approvals.kasanket64.workers.dev"
CHANNEL = "UCeoZXkaJDtdTHafgoZeDcAA"
lock = threading.Lock()
last_result = None
spec = importlib.util.spec_from_file_location("neon_highlights", ROOT / "third-party/neonclipping/highlights.py")
neon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(neon)
neon.cv2.setNumThreads(1)
public_key = load_pem_public_key((ROOT / "live-public.pem").read_bytes())
_twitch_token = {"value": None, "expires": 0}


def verified(body, signature, now=None):
    public_key.verify(base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)), body)
    job = json.loads(body)
    now = time.time() if now is None else now
    if (job.get("callback") != ORIGIN or job.get("channel") != CHANNEL
            or job.get("source_id") not in ("twitch:lacy", "twitch:reviewed")
            or not isinstance(job.get("token"), str) or not 30 < len(job["token"]) < 2000
            or type(job.get("exp")) not in (int, float)
            or not now < job["exp"] <= now + 300):
        raise ValueError("Invalid work request")
    return job


def record_lookup_failure(result, area, error=None, error_type=None):
    result["lookup_failures"] = min(40, result.get("lookup_failures", 0) + 1)
    failures = result.setdefault("lookup_errors", [])
    if len(failures) >= 12:
        return
    detail = {"area": area}
    name = error_type or (type(error).__name__ if error is not None else None)
    if isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,39}", name):
        detail["error_type"] = name
    status = getattr(error, "code", None) or getattr(error, "status", None)
    if type(status) is not int or not 400 <= status <= 599:
        match = re.search(r"\bHTTP Error\s+(401|403|404|429|5\d\d)\b", str(error)) if error is not None else None
        status = int(match.group(1)) if match else None
    if type(status) is int and 400 <= status <= 599:
        detail["http_status"] = status
    if area == "global_clip_lookup" and isinstance(error, RuntimeError) and str(error) == "Twitch global discovery credentials are not configured":
        detail["code"] = "twitch_credentials_missing"
    failures.append(detail)


def post(job, route, data, content_type="application/json"):
    body = data if isinstance(data, bytes) else json.dumps(data).encode()
    request = Request(ORIGIN + "/live/" + route, data=body, method="POST",
                      headers={"Authorization": "Bearer " + job["token"], "Content-Type": content_type,
                               "User-Agent": "daily-video-bot/1.0", "Accept": "application/json"})
    try:
        with urlopen(request, timeout=180) as response:
            return json.load(response)
    except HTTPError as error:
        error.gateway = "provider"
        if "application/json" in error.headers.get("Content-Type", ""):
            try:
                details = json.loads(error.read(1000))
                label = details.get("error")
                if label in ("Denied", "Live monitoring disabled"):
                    error.gateway = label
                if details.get("provider") == "Gemini" and type(details.get("provider_status")) is int and 400 <= details["provider_status"] <= 599:
                    error.gateway = "Gemini"
                    error.provider_status = details["provider_status"]
            except (ValueError, UnicodeDecodeError):
                pass
        raise


class Quiet:
    def debug(self, *args):
        pass

    warning = error = debug


def ffmpeg(args, cwd):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-threads", "2",
                    "-filter_complex_threads", "2", *args], cwd=cwd, check=True,
                   timeout=160, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def probe(path):
    return json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_format",
                      "-show_streams", "-of", "json", str(path)], timeout=15))


def inspection(path, duration):
    details = probe(path)
    visual = next(s for s in details["streams"] if s["codec_type"] == "video")
    if (visual["width"], visual["height"]) != (720, 1280) or abs(float(details["format"]["duration"]) - duration) > .15:
        raise ValueError("Invalid export")
    raw = path.read_bytes()
    if not 0 < len(raw) < 19_000_000:
        raise ValueError("Invalid export size")
    frames,audio=live_evidence(path,0,duration,width=360)
    return raw, {"duration": duration, "sha256": hashlib.sha256(raw).hexdigest(), "frames": frames, "audio": audio}


def process_media(job, policy, history, source, folder, absolute, source_url, slots, result, deadline):
    duration = float(probe(source)["format"]["duration"])
    if duration < 12:
        return False
    length = min(18, int(duration))
    used = [(x["start"], x["start"] + x.get("duration", 24)) for x in history
            if x.get("source_id") == job["source_id"] and x.get("start") is not None]
    result["stage"] = "selection"
    for candidate in neon.rank(source, duration, count=2, length=length):
        if time.monotonic() >= deadline or not slots:
            return False
        # Neon centers its activity peak; shift it earlier so viewers reach the event sooner.
        start = min(int(candidate["start"]) + 3, int(duration - length))
        stop = start + length
        if (stop > duration or (candidate.get("features", {}).get("motion") or 0) < .015
                or any(absolute + start < b and a < absolute + stop for a, b in used)):
            continue
        result["stage"] = "plan_frames"
        try:
            frames, audio = live_evidence(source, start, length, width=640)
        except subprocess.CalledProcessError:
            result["damaged_windows"] = result.get("damaged_windows", 0) + 1
            continue
        result["stage"] = "plan"
        recent = [str(x.get("payoff") or x.get("title") or x.get("hook"))[:240]
                  for x in history[-20:] if x.get("payoff") or x.get("title") or x.get("hook")]
        plan = None
        for attempt in range(2):
            try:
                plan = post(job, "plan", {"creator": policy["user"], "frames": frames, "audio": audio, "recent_events": recent})
                break
            except HTTPError as error:
                if getattr(error, "gateway", None) != "Gemini" or getattr(error, "provider_status", None) not in (429, 500, 502, 503, 504):
                    raise
                if attempt:
                    result["ai_failures"] = result.get("ai_failures", 0) + 1
                    break
                result["ai_retries"] = result.get("ai_retries", 0) + 1
                time.sleep(2)
        if plan is None:
            continue
        if plan.get("usable") is not True:
            result["screened"] = result.get("screened", 0) + 1
            continue
        slot = slots.pop(0)
        metadata = dict(source_id=job["source_id"], creator=policy["user"], slot=slot, start=absolute+start,
            duration=length, batchDay=job["batchDay"], category="GTA 6 gameplay",
            credit=policy["credit"], source_facts=policy["facts"], sources=[policy.get("campaign") or policy.get("permission_evidence_url"), source_url],
            title=plan["title"], hook=plan["hook"],
            script="Editorial summary of the source highlight. " + plan["payoff"], clipLanguage="en",
            analysis=dict(angle=plan["payoff"][:240], audience="GTA VI viewers", story_arc=plan["payoff"][:240],
                emotion="Surprise", sound_plan="Original synchronized stream commentary and gameplay audio",
                cta=plan["cta"]))
        result["stage"] = "reservation"
        reservation = post(job, "short", metadata)
        if reservation.get("skip"):
            continue
        result["stage"] = "render"
        output = render_live(source, (start, stop), folder, policy, plan)
        raw, review = inspection(output, length)
        result["stage"] = "inspection"
        approved = post(job, "inspect/" + reservation["id"], review)
        used.append((absolute+start, absolute+stop))
        history.append({**metadata, "id": reservation["id"]})
        if approved.get("passed") is True:
            result["stage"] = "delivery"
            cover = folder / "cover.jpg"
            if cover.is_file() and cover.stat().st_size <= 750_000:
                try:
                    post(job, "cover/" + reservation["id"], cover.read_bytes(), "image/jpeg")
                except Exception:
                    result["thumbnail_failures"] = result.get("thumbnail_failures", 0) + 1
            else:
                result["thumbnail_failures"] = result.get("thumbnail_failures", 0) + 1
            post(job, "preview/" + reservation["id"], raw, "video/mp4")
            result["delivered"] += 1
            return True
        result["held"] += 1
    return True


def capture_media(job, policy, history, media, source_url, slots, result, deadline, *, live):
    formats = [f for f in media.get("formats", [])
               if isinstance(f, dict) and f.get("url") and f.get("vcodec") != "none"
               and (f.get("height") is None or (type(f.get("height")) is int and 360 <= f["height"] <= 1080))]
    if not formats:
        result["format_skips"] = result.get("format_skips", 0) + 1
        return False
    selected = min(formats, key=lambda f: abs((f.get("height") or 480) - 480))
    job["source_id"] = "twitch:" + str(media["id"])
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / "live.mkv"
        absolute = math.floor(time.time()) - 30 if live else 0
        result["stage"] = "capture"
        try:
            ffmpeg(["-rw_timeout", "15000000", "-protocol_whitelist", "https,tls,tcp,crypto",
                    "-i", selected["url"], "-t", str(90 if live else min(media["duration"], 90)),
                    "-fs", "64000000", "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", str(source)], folder)
        except subprocess.SubprocessError:
            result["capture_failures"] = result.get("capture_failures", 0) + 1
            return False
        return process_media(job, policy, history, source, folder, absolute, source_url, slots, result, deadline)


def recent_clips(client, job, policy, history, seen, result, deadline):
    result["stage"] = "clip_lookup"
    try:
        listing = client.extract_info("https://www.twitch.tv/" + policy["user"] + "/clips?filter=clips&range=7d", download=False, process=False)
    except Exception as error:
        record_lookup_failure(result, "clip_listing", error)
        return
    result["clip_listings"] = result.get("clip_listings", 0) + 1
    entries = listing.get("entries") if isinstance(listing, dict) else None
    if isinstance(entries, (dict, str, bytes)) or not isinstance(entries, Iterable):
        record_lookup_failure(result, "clip_listing_shape", error_type="MissingEntries" if entries is None else "UnexpectedEntries")
        entries = []
    else:
        try:
            entries = list(islice(entries, 60))
        except Exception as error:
            record_lookup_failure(result, "clip_listing_entries", error)
            return
    result["clip_entries"] = result.get("clip_entries", 0) + len(entries)
    entries = sorted(entries, key=lambda entry: (
        entry.get("view_count", 0) if isinstance(entry, dict) and type(entry.get("view_count")) is int else 0,
        entry.get("timestamp", 0) if isinstance(entry, dict) and type(entry.get("timestamp")) in (int, float) else 0),
        reverse=True)
    history_items = history if isinstance(history, (list, tuple)) else []
    used = {x.get("source_id") for x in history_items if isinstance(x, dict)}
    if isinstance(seen, set):
        used.update(x for x in seen if isinstance(x, str))
    cutoff = max(datetime(2026, 11, 18, tzinfo=timezone.utc).timestamp(), time.time()-7*86400)
    checked = 0
    for entry in entries:
        if time.monotonic() >= deadline or checked >= 6:
            break
        if not isinstance(entry, dict):
            record_lookup_failure(result, "clip_entry_shape", error_type="UnexpectedEntry")
            continue
        clip_id = str(entry.get("id", ""))
        url = entry.get("url", "")
        source_id = "twitch:" + clip_id
        if (not re.fullmatch(r"[A-Za-z0-9_-]{5,40}", clip_id) or source_id in used
                or not isinstance(url, str)
                or not re.fullmatch(r"https://www\.twitch\.tv/" + policy["user"] + r"/clip/[A-Za-z0-9_-]+", url)):
            continue
        checked += 1
        try:
            clip = client.extract_info(url, download=False)
        except Exception as error:
            record_lookup_failure(result, "clip_detail", error)
            continue
        if not isinstance(clip, dict):
            record_lookup_failure(result, "clip_detail_shape", error_type="UnexpectedResponse")
            continue
        categories = clip.get("categories")
        if not isinstance(categories, (list, tuple)):
            categories = []
        eligible = (str(clip.get("id")) == clip_id and str(clip.get("channel_id")) == policy.get("clips_channel_id")
            and isinstance(clip.get("timestamp"), (int, float)) and cutoff <= clip["timestamp"] <= time.time()+300
            and any(str(c).casefold() in ("grand theft auto vi", "grand theft auto 6", "gta vi", "gta 6") for c in categories)
            and isinstance(clip.get("duration"), (int, float)) and 12 <= clip["duration"] <= 90)
        if eligible:
            result["eligible_clips"] = result.get("eligible_clips", 0) + 1
            yield clip, url
        else:
            post(job, "clip-history", {"creator": policy["user"], "source_id": source_id})
            seen.add(source_id)


def twitch_json(path, params=None):
    client_id = os.environ.get("TWITCH_CLIENT_ID", "").strip()
    client_secret = os.environ.get("TWITCH_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise RuntimeError("Twitch global discovery credentials are not configured")
    now = time.time()
    if not _twitch_token["value"] or now >= _twitch_token["expires"] - 60:
        request = Request("https://id.twitch.tv/oauth2/token", data=urlencode({
            "client_id": client_id, "client_secret": client_secret,
            "grant_type": "client_credentials"}).encode(), method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "daily-video-bot/1.0"})
        with urlopen(request, timeout=15) as response:
            token = json.load(response)
        if not isinstance(token.get("access_token"), str) or not isinstance(token.get("expires_in"), int):
            raise ValueError("Twitch token response was invalid")
        _twitch_token.update(value=token["access_token"], expires=now + token["expires_in"])
    url = "https://api.twitch.tv/helix/" + path
    if params:
        url += "?" + urlencode(params, doseq=True)
    request = Request(url, headers={"Client-Id": client_id, "Authorization": "Bearer " + _twitch_token["value"],
                                    "User-Agent": "daily-video-bot/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=15) as response:
        payload = json.load(response)
    data = payload.get("data")
    if not isinstance(data, list):
        raise ValueError("Twitch API response was invalid")
    return data


def gta_game_id():
    games = twitch_json("games", {"name": "Grand Theft Auto VI"})
    game = next((item for item in games if item.get("name", "").casefold() in
                 ("grand theft auto vi", "grand theft auto 6")), None)
    if not game or not isinstance(game.get("id"), str):
        raise ValueError("GTA VI game listing was unavailable")
    return game["id"]


DISCOVERY_CATEGORIES = ("Grand Theft Auto VI", "Just Chatting")


def global_recent_clips(client, job, creators, history, seen, result, deadline, game_id=None):
    """Discover popular clips across game and comedy categories; render only cleared GTA VI sources."""
    result["stage"] = "clip_lookup"
    started_at = datetime.fromtimestamp(time.time()-7*86400, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    try:
        games = twitch_json("games/top", {"first": 8})
        games.extend(twitch_json("games", {"name": DISCOVERY_CATEGORIES}))
        game_ids = {}
        for item in games:
            if (isinstance(item, dict) and isinstance(item.get("id"), str)
                    and isinstance(item.get("name"), str) and len(item["name"]) <= 40):
                game_ids.setdefault(item["name"].casefold(), (item["name"], item["id"]))
        categories = {name: game_id for name, game_id in game_ids.values()}
        if not categories:
            raise ValueError("Twitch returned no content categories")
    except Exception as error:
        record_lookup_failure(result, "global_clip_lookup", error)
        return
    clips = []
    for category, category_id in categories.items():
        if time.monotonic() >= deadline:
            break
        try:
            found = twitch_json("clips", {"game_id": category_id, "first": 100, "started_at": started_at})
        except Exception as error:
            record_lookup_failure(result, "global_clip_lookup", error)
            continue
        result["clip_listings"] = result.get("clip_listings", 0) + 1
        result["clip_entries"] = result.get("clip_entries", 0) + len(found)
        clips.extend((item, category) for item in found if isinstance(item, dict))
    if not categories:
        return
    result["global_discovery_available"] = True
    used = {x.get("source_id") for x in history if isinstance(x, dict)}
    if isinstance(seen, set):
        used.update(x for x in seen if isinstance(x, str))
    by_user = {p["user"].casefold(): p for p in creators if isinstance(p, dict) and isinstance(p.get("user"), str)}
    allowed_ids = {}
    if by_user:
        try:
            users = twitch_json("users", {"login": [policy["user"] for policy in by_user.values()]})
            for user in users:
                policy = by_user.get(str(user.get("login", "")).casefold())
                if policy and isinstance(user.get("id"), str):
                    allowed_ids[user["id"]] = policy
        except Exception as error:
            record_lookup_failure(result, "broadcaster_lookup", error)
    # Recent clips from configured creators are added even when they fall below the global chart.
    known_clip_ids = {item.get("id") for item, _ in clips}
    for broadcaster_id in allowed_ids:
        if time.monotonic() >= deadline:
            break
        try:
            creator_clips = twitch_json("clips", {"broadcaster_id": broadcaster_id, "first": 100, "started_at": started_at})
        except Exception as error:
            record_lookup_failure(result, "creator_clip_lookup", error)
            continue
        result["clip_listings"] = result.get("clip_listings", 0) + 1
        result["clip_entries"] = result.get("clip_entries", 0) + len(creator_clips)
        for item in creator_clips:
            if isinstance(item, dict) and item.get("id") not in known_clip_ids:
                category = next((name for name, category_id in categories.items() if item.get("game_id") == category_id), None)
                if category:
                    clips.append((item, category))
                    known_clip_ids.add(item.get("id"))
    clips.sort(key=lambda pair: pair[0].get("view_count", 0) if type(pair[0].get("view_count")) is int else 0, reverse=True)
    leads = []
    lead_categories = set()
    checked = 0
    for item, category in clips:
        if time.monotonic() >= deadline or checked >= 12:
            break
        clip_id = item.get("id")
        broadcaster_id = item.get("broadcaster_id")
        creator_name = item.get("broadcaster_name")
        url = item.get("url", "")
        if (not isinstance(clip_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{5,40}", clip_id)
                or not isinstance(broadcaster_id, str)
                or not isinstance(url, str) or not re.fullmatch(r"https://(?:www\.twitch\.tv/[A-Za-z0-9_]+/clip/|clips\.twitch\.tv/)[A-Za-z0-9_-]{5,40}", url)
                or type(item.get("duration")) not in (int, float) or not 12 <= item["duration"] <= 90):
            continue
        source_id = "twitch:" + clip_id
        if source_id in used:
            continue
        policy = allowed_ids.get(broadcaster_id)
        # The live renderer currently inspects gameplay only; other categories stay discovery leads.
        if policy is None or category != "Grand Theft Auto VI":
            if (category not in lead_categories and isinstance(creator_name, str)
                    and re.fullmatch(r"[A-Za-z0-9 _.-]{1,40}", creator_name) and len(leads) < 12):
                leads.append({"name": creator_name, "url": url, "category": category,
                              "title": str(item.get("title", ""))[:120]})
                lead_categories.add(category)
            continue
        checked += 1
        try:
            media = client.extract_info(url, download=False)
        except Exception as error:
            record_lookup_failure(result, "global_clip_detail", error)
            continue
        media_categories = media.get("categories") if isinstance(media, dict) else None
        if not isinstance(media_categories, (list, tuple)):
            media_categories = []
        if (not isinstance(media, dict) or str(media.get("id")) != clip_id
                or str(media.get("channel_id")) != broadcaster_id
                or not any(str(value).casefold() == category.casefold() for value in media_categories)
                or not isinstance(media.get("timestamp"), (int, float))
                or media["timestamp"] < time.time()-7*86400
                or not 12 <= float(media.get("duration", 0)) <= 90):
            continue
        result["eligible_clips"] = result.get("eligible_clips", 0) + 1
        yield policy, media, url
    result["unreviewed_creators"] = leads

def run(job):
    global last_result
    result = {"delivered": 0, "held": 0, "state": "complete", "stage": "lookup", "unreviewed_creators": [],
              "streams_checked": 0, "live_gta_streams": 0, "clip_listings": 0,
              "clip_entries": 0, "eligible_clips": 0, "lookup_failures": 0, "lookup_errors": []}
    try:
        history = post(job, "short-history", {})
        slots = [n for n in range(1, 41) if not any(x["id"] == job["batchDay"] + f"-g{n:02d}-short" for x in history)]
        if not slots:
            return
        creators = job.get("creators", [])
        if not isinstance(creators, list):
            creators = []
        seen = set(post(job, "clip-history", {})) if any(p.get("clips_channel_id") for p in creators) else set()
        # Ask Twitch which approved creators are live before resolving any channel pages.
        deadline = time.monotonic() + 600
        valid_creators = [policy for policy in creators if isinstance(policy.get("user"), str)
                          and re.fullmatch(r"[a-z0-9_]{3,25}", policy["user"])]
        result["streams_checked"] = len(valid_creators)
        game_id = None
        live_users = set()
        live_viewers = {}
        if valid_creators:
            try:
                game_id = gta_game_id()
                streams = twitch_json("streams", {"user_login": [policy["user"] for policy in valid_creators],
                                                   "game_id": game_id, "type": "live"})
                live_viewers = {str(stream.get("user_login", "")).casefold():
                                stream.get("viewer_count", 0) if type(stream.get("viewer_count")) is int else 0
                                for stream in streams if stream.get("game_id") == game_id}
                live_users = set(live_viewers)
            except Exception as error:
                record_lookup_failure(result, "live_stream_lookup", error)
                # If Helix is temporarily unavailable, retain the old reviewed-source
                # check; yt-dlp confirms whether each approved creator is actually live.
                live_users = {policy["user"].casefold() for policy in valid_creators}
        result["live_gta_streams"] = len(live_users)
        if live_users:
            with YoutubeDL({"quiet": True, "logger": Quiet(), "socket_timeout": 10,
                            "retries": 0, "extractor_retries": 0}) as client:
                for policy in sorted(valid_creators,
                                     key=lambda item: live_viewers.get(item["user"].casefold(), 0), reverse=True):
                    user = policy["user"]
                    if user.casefold() not in live_users or time.monotonic() >= deadline:
                        continue
                    result["stage"] = "lookup"
                    try:
                        stream = client.extract_info("https://www.twitch.tv/" + user, download=False)
                    except Exception as error:
                        record_lookup_failure(result, "live_channel", error)
                        continue
                    if (stream and stream.get("is_live") and stream.get("uploader_id", "").casefold() == user
                            and re.fullmatch(r"[0-9]{9,20}", str(stream.get("id", "")))):
                        capture_media(job, policy, history, stream, "https://www.twitch.tv/" + user, slots, result, deadline, live=True)
                    if result["delivered"] or not slots:
                        break
        if not result["delivered"] and slots:
            with YoutubeDL({"quiet": True, "logger": Quiet(), "socket_timeout": 10,
                            "retries": 0, "extractor_retries": 0}) as client:
                for policy, clip, url in global_recent_clips(client, job, creators, history, seen, result, deadline, game_id=game_id):
                    complete = capture_media(job, policy, history, clip, url, slots, result, deadline, live=False)
                    if complete:
                        post(job, "clip-history", {"creator": policy["user"], "source_id": "twitch:" + str(clip["id"])})
                        seen.add("twitch:" + str(clip["id"]))
                    if result["delivered"] or not slots:
                        break
                # Keep the existing reviewed creator feeds working when Twitch API
                # credentials are missing or the global endpoint is temporarily unavailable.
                if not result.get("global_discovery_available") and not result["delivered"] and slots:
                    for policy in creators:
                        if not policy.get("clips_channel_id") or time.monotonic() >= deadline:
                            continue
                        for clip, url in recent_clips(client, job, policy, history, seen, result, deadline):
                            complete = capture_media(job, policy, history, clip, url, slots, result, deadline, live=False)
                            if complete:
                                post(job, "clip-history", {"creator": policy["user"], "source_id": "twitch:" + str(clip["id"])})
                                seen.add("twitch:" + str(clip["id"]))
                            if result["delivered"] or not slots:
                                break
                        if result["delivered"] or not slots:
                            break
    except Exception as error:
        result["state"] = "failed"
        result["error_type"] = type(error).__name__
        result["error_stage"] = result.get("stage", "unknown")
        if hasattr(error, "code"):
            result["http_status"] = error.code
            result["gateway"] = getattr(error, "gateway", "upstream")
            if hasattr(error, "provider_status"):
                result["provider_status"] = error.provider_status
        if isinstance(error, subprocess.CalledProcessError):
            result["returncode"] = error.returncode
            if error.stderr and not any("https://" in str(arg) for arg in error.cmd):
                result["media_error"] = error.stderr.decode(errors="replace")[-400:]
    finally:
        last_result = result
        try:
            post(job, "report", result)
        except Exception as error:
            result["report_error"] = type(error).__name__
            if hasattr(error, "code"):
                result["report_status"] = error.code
        print(json.dumps(result), flush=True)
        lock.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(200 if self.path == "/health" else 404,
                   {"engine": "NeonClipping", "revision": os.environ.get("RENDER_GIT_COMMIT", "unknown")[:12], "busy": lock.locked(),
                    "last_result": last_result} if self.path == "/health" else {})

    def do_POST(self):
        if self.path != "/watch":
            return self.reply(404, {})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 10000:
                raise ValueError("Invalid length")
            job = verified(self.rfile.read(length), self.headers.get("X-Live-Signature", ""))
        except Exception:
            return self.reply(403, {"error": "Denied"})
        if not lock.acquire(blocking=False):
            return self.reply(409, {"busy": True})
        threading.Thread(target=run, args=(job,), daemon=True).start()
        self.reply(202, {"accepted": True})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "10000"))), Handler).serve_forever()


