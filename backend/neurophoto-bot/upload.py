"""File upload utilities - S3 + fallback to catbox.moe."""
import os
import io
import time
import hashlib
import json
import urllib.request
from pathlib import Path
from PIL import Image

_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
_LOCAL_CACHE_DIR = Path(__file__).parent.parent.parent / 'static' / 'neurophoto'
_LOCAL_CACHE_MAP = _LOCAL_CACHE_DIR / '_cache_map.json'


def _save_local_cache(img_bytes, filename):
    """Save image bytes to local cache for VK photo upload."""
    try:
        _LOCAL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        local_path = _LOCAL_CACHE_DIR / filename
        local_path.write_bytes(img_bytes)
    except Exception:
        pass


def _link_cache_to_url(filename, url):
    """Create a mapping from URL hash to local filename for fast lookup."""
    if not url:
        return
    try:
        _LOCAL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        mapping = {}
        if _LOCAL_CACHE_MAP.is_file():
            mapping = json.loads(_LOCAL_CACHE_MAP.read_text())
        url_hash = hashlib.md5(url.encode()).hexdigest()
        mapping[url_hash] = filename
        _LOCAL_CACHE_MAP.write_text(json.dumps(mapping))
    except Exception:
        pass


def compress_photo(photo_bytes, max_size=1024):
    """Compress photo to JPEG, resize if needed."""
    try:
        img = Image.open(io.BytesIO(photo_bytes))
        if img.mode == 'RGBA':
            img = img.convert('RGB')
        w, h = img.size
        ratio = min(max_size / w, max_size / h)
        if ratio < 1:
            img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=80)
        return buf.getvalue()
    except Exception as e:
        return photo_bytes


def upload_photo(img_bytes, filename):
    """Upload photo bytes, returns public URL or None. Tries S3 first, then catbox.moe.
    Also saves a local cache copy for VK photo upload.
    """
    _save_local_cache(img_bytes, filename)
    
    aws_key = os.environ.get('AWS_ACCESS_KEY_ID')
    aws_secret = os.environ.get('AWS_SECRET_ACCESS_KEY')
    if aws_key and aws_secret:
        try:
            import boto3
            s3 = boto3.client('s3',
                endpoint_url='https://bucket.intellect-pro.online',
                aws_access_key_id=aws_key,
                aws_secret_access_key=aws_secret
            )
            key = f'neurophoto/{filename}'
            s3.put_object(Bucket='files', Key=key, Body=img_bytes, ContentType='image/jpeg')
            cdn_project = os.environ.get('CDN_PROJECT_ID', 'neurophoto')
            url = f"https://cdn.intellect-pro.online/projects/{cdn_project}/bucket/{key}"
            _link_cache_to_url(filename, url)
            return url
        except Exception as e:
            pass
    url = upload_temp_url(img_bytes, filename)
    _link_cache_to_url(filename, url)
    return url


def get_local_url(filename):
    """Construct a local URL for VK photo upload fallback."""
    tg_proxy = os.environ.get('TG_PROXY_URL', 'https://intellect-pro.online/tg-proxy')
    base = tg_proxy.replace('/tg-proxy', '')
    return f'{base}/cdn-cache/neurophoto/{filename}'


def upload_temp_url(img_bytes, filename='gen.png'):
    """Upload image to catbox.moe free hosting as fallback."""
    _save_local_cache(img_bytes, filename)
    try:
        boundary = f'------Boundary{int(time.time())}'
        body = b'--' + boundary.encode() + b'\r\n'
        body += b'Content-Disposition: form-data; name="reqtype"\r\n\r\nfileupload\r\n'
        body += b'--' + boundary.encode() + b'\r\n'
        body += b'Content-Disposition: form-data; name="fileToUpload"; filename="' + filename.encode() + b'"\r\n'
        body += b'Content-Type: image/png\r\n\r\n'
        body += img_bytes
        body += b'\r\n--' + boundary.encode() + b'--\r\n'
        req = urllib.request.Request(
            'https://catbox.moe/user/api.php',
            data=body,
            headers={'Content-Type': f'multipart/form-data; boundary={boundary}', 'User-Agent': _UA}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            url = resp.read().decode().strip()
            if url.startswith('http'):
                _link_cache_to_url(filename, url)
                return url
    except Exception:
        pass
    return None
