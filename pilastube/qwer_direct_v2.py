# QWER_DIRECT_ENGINE_V2
"""Use directly returned playback URLs only, otherwise use original extractor."""
import json
import re
import time
import urllib.request
import urllib.parse
import urllib.error

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _opener():
    return urllib.request.build_opener(_NoRedirect())


def _media_url(value):
    if not isinstance(value, str):
        return False
    try:
        p = urllib.parse.urlsplit(value)
        return (p.scheme == 'https' and p.hostname is not None
                and (p.hostname == 'googlevideo.com' or p.hostname.endswith('.googlevideo.com'))
                and not p.username and not p.password and p.port in (None, 443))
    except ValueError:
        return False


def _num(x):
    try:
        return max(0, int(x or 0))
    except (ValueError, TypeError, OverflowError):
        return 0


def convert(response, video_id):
    if response.get('playabilityStatus', {}).get('status') != 'OK':
        return None
    details = response.get('videoDetails') or {}
    if details.get('videoId') != video_id or details.get('isLiveContent') or details.get('isLive'):
        return None
    stream = response.get('streamingData') or {}
    formats = []
    for f in (stream.get('formats') or []) + (stream.get('adaptiveFormats') or []):
        if not isinstance(f, dict) or not _media_url(f.get('url')) or f.get('drmFamilies') or f.get('drmTrackType'):
            continue
        mime = f.get('mimeType') or ''
        m = re.search(r'codecs="([^"]+)"', mime)
        if not m:
            continue
        codecs = [x.strip() for x in m.group(1).split(',')]
        vc = next((x for x in codecs if x.startswith(('avc1', 'avc3', 'vp9', 'vp09', 'av01'))), 'none')
        ac = next((x for x in codecs if x.startswith(('mp4a', 'opus', 'vorbis'))), 'none')
        if vc == ac == 'none':
            continue
        if vc != 'none' and not 0 < _num(f.get('height')) <= 480:
            continue
        a = f.get('audioTrack') or {}
        lang = str(a.get('id') or '').split('.')[0]
        formats.append({'format_id': str(f.get('itag') or ''), 'url': f['url'],
                        'ext': 'm4a' if vc == 'none' and 'mp4' in mime else ('mp4' if 'mp4' in mime else 'webm'),
                        'protocol': 'https', 'vcodec': vc, 'acodec': ac,
                        'height': _num(f.get('height')), 'width': _num(f.get('width')),
                        'fps': _num(f.get('fps')), 'tbr': _num(f.get('bitrate')) / 1000,
                        'abr': _num(f.get('bitrate')) / 1000 if vc == 'none' else None,
                        'language': lang or None, 'language_preference': 10 if a.get('audioIsDefault') else 0,
                        'format_note': '(original)' if a.get('audioIsDefault') else ''})
    if not formats:
        return None
    info = {'id': video_id, 'title': details.get('title') or '',
            'duration': _num(details.get('lengthSeconds')), 'is_live': False,
            'formats': formats, 'chapters': [], 'subtitles': {}, 'automatic_captions': {}}
    cap = (response.get('captions') or {}).get('playerCaptionsTracklistRenderer') or {}
    for track in cap.get('captionTracks') or []:
        url = track.get('baseUrl') or ''
        p = urllib.parse.urlsplit(url)
        if p.scheme != 'https' or p.hostname not in ('www.youtube.com', 'youtube.com') or p.username or p.password:
            continue
        q = [(k,v) for k,v in urllib.parse.parse_qsl(p.query, keep_blank_values=True) if k != 'fmt']
        q.append(('fmt','vtt'))
        url = urllib.parse.urlunsplit(p._replace(query=urllib.parse.urlencode(q)))
        lang = track.get('languageCode')
        if lang:
            table = info['automatic_captions' if track.get('kind') == 'asr' else 'subtitles']
            table.setdefault(lang, []).append({'ext':'vtt', 'url':url})
    return info


def _probe(url):
    if not _media_url(url):
        return False
    req = urllib.request.Request(url, headers={'Range':'bytes=0-0', 'User-Agent':'Mozilla/5.0'})
    with _opener().open(req, timeout=4) as r:
        return r.status in (200, 206) and bool(r.read(1))


def fetch(app, video, quality, codec, YX, log):
    started = time.monotonic()
    def miss(reason):
        log('DIRECT fallback reason=%s seconds=%.2f' % (reason, time.monotonic()-started), 'YTDLP')
        return None
    try:
        if getattr(video, 'is_live', False):
            return miss('live')
        if app.prefs.get('proxy', '') or app.prefs.get('player_client', 'Default') != 'Default':
            return miss('custom network/client')
        vid = str(video.id)
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid):
            return miss('invalid id')
        auth = YX.get_auth()
        # Reuse only the existing authenticated YouTube session; do not export tokens.
        if not auth.logged_in():
            return miss('not signed in')
        token = auth.ensure_access_token()
        if not token:
            return miss('no session')
        body = auth._tv_context(hl='ko', gl='KR')
        # Respect the server's playability decision without overriding age/content checks.
        body.pop('racyCheckOk', None)
        body.pop('contentCheckOk', None)
        body['videoId'] = vid
        headers = dict(auth._innertube_headers(token))
        headers['Content-Type'] = 'application/json'
        req = urllib.request.Request('https://www.youtube.com/youtubei/v1/player',
            data=json.dumps(body).encode('utf-8'), headers=headers, method='POST')
        with _opener().open(req, timeout=8) as r:
            raw = r.read(4*1024*1024+1)
        if len(raw) > 4*1024*1024:
            return miss('response too large')
        response = json.loads(raw)
        status = response.get('playabilityStatus', {}).get('status')
        if status != 'OK':
            return miss('server did not return playable response')
        info = convert(response, vid)
        if not info:
            return miss('no directly usable formats')
        v, a, height, note = YX.select_formats(info, quality, codec,
                                                audio_lang=app._current_audio_lang())
        if not v or not (a or any(f['url'] == v and f['acodec'] != 'none' for f in info['formats'])):
            return miss('no complete audio/video pair')
        if not _probe(v) or (a and not _probe(a)):
            return miss('stream probe failed')
        log('DIRECT metadata seconds=%.2f height=%s formats=%d' %
            (time.monotonic()-started, height, len(info['formats'])), 'YTDLP')
        return info
    except Exception as e:
        # Never log exception messages, headers, token, or signed URLs.
        return miss(type(e).__name__)


def try_metadata(app, args, YX, log):
    """Only intercept single-video metadata; return None for all other calls."""
    from types import SimpleNamespace
    import subprocess
    if '--dump-single-json' not in args or '--no-playlist' not in args or not args:
        return None
    try:
        p = urllib.parse.urlsplit(args[-1])
        if p.scheme != 'https' or p.hostname not in ('www.youtube.com', 'youtube.com', 'm.youtube.com') or p.path != '/watch':
            return None
        vid = urllib.parse.parse_qs(p.query).get('v', [''])[0]
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid):
            return None
        quality = getattr(app, 'session_quality', None) or app.prefs.get('quality', 'Auto')
        codec = getattr(app, 'session_codec', None) or app.prefs.get('video_codec', 'Auto')
        info = fetch(app, SimpleNamespace(id=vid, is_live=False), quality, codec, YX, log)
        if info is None:
            return None
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps(info), stderr='')
    except Exception as exc:
        log('DIRECT fallback reason=%s' % type(exc).__name__, 'YTDLP')
        return None
