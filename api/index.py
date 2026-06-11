import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import the Flask app from server.py (routes only, no static serving)
from flask import Flask, jsonify, Response, request
import asyncio, hashlib, time, edge_tts

app = Flask(__name__)

# Serve static files and SPA
@app.route('/')
def serve_index():
    return _serve_static('index.html')

@app.route('/<path:filename>')
def serve_static(filename):
    # Don't interfere with API routes
    if filename.startswith('api/'):
        return jsonify({'error':'not found'}), 404
    return _serve_static(filename)

def _serve_static(filename):
    import os.path
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    filepath = os.path.join(base, filename)
    if os.path.isfile(filepath):
        mime_map = {'.html':'text/html','.json':'application/json','.js':'application/javascript','.css':'text/css','.svg':'image/svg+xml','.ico':'image/x-icon'}
        ext = os.path.splitext(filename)[1].lower()
        return Response(open(filepath,'rb').read(), mimetype=mime_map.get(ext,'application/octet-stream'))
    # SPA fallback: return index.html for all non-API routes
    if not filename.startswith('api/') and os.path.isfile(os.path.join(base,'index.html')):
        return Response(open(os.path.join(base,'index.html'),'rb').read(), mimetype='text/html')
    return jsonify({'error':'not found'}), 404

VOICES = [
    {"id":"zh-CN-XiaoxiaoNeural","name":"晓晓","group":"中文普通话","gender":"女","desc":"活泼温暖"},
    {"id":"zh-CN-YunxiNeural","name":"云希","group":"中文普通话","gender":"男","desc":"沉稳磁性"},
    {"id":"zh-CN-YunjianNeural","name":"云健","group":"中文普通话","gender":"男","desc":"阳光运动"},
    {"id":"zh-CN-XiaoyiNeural","name":"晓伊","group":"中文普通话","gender":"女","desc":"温柔知性"},
    {"id":"zh-CN-YunyangNeural","name":"云扬","group":"中文普通话","gender":"男","desc":"新闻播音"},
    {"id":"zh-CN-XiaochenNeural","name":"晓辰","group":"中文普通话","gender":"女","desc":"自然亲切"},
    {"id":"zh-CN-XiaohanNeural","name":"晓涵","group":"中文普通话","gender":"女","desc":"知性优雅"},
    {"id":"zh-CN-XiaomengNeural","name":"晓萌","group":"中文普通话","gender":"女","desc":"少女清甜"},
    {"id":"zh-CN-XiaoshuangNeural","name":"晓双","group":"中文普通话","gender":"女","desc":"童声可爱"},
    {"id":"zh-HK-HiuMaanNeural","name":"曉曼","group":"粤语","gender":"女","desc":"温柔"},
    {"id":"zh-HK-HiuGaaiNeural","name":"曉佳","group":"粤语","gender":"女","desc":"活泼"},
    {"id":"zh-HK-WanLungNeural","name":"雲龍","group":"粤语","gender":"男","desc":"沉稳"},
    {"id":"zh-TW-HsiaoChenNeural","name":"曉臻","group":"台湾国语","gender":"女","desc":"自然"},
    {"id":"zh-TW-HsiaoYuNeural","name":"曉雨","group":"台湾国语","gender":"女","desc":"温柔"},
    {"id":"zh-TW-YunJheNeural","name":"雲哲","group":"台湾国语","gender":"男","desc":"沉稳"},
    {"id":"en-US-JennyNeural","name":"Jenny","group":"英语(美式)","gender":"女","desc":"Friendly"},
    {"id":"en-US-AriaNeural","name":"Aria","group":"英语(美式)","gender":"女","desc":"Warm"},
    {"id":"en-US-GuyNeural","name":"Guy","group":"英语(美式)","gender":"男","desc":"Professional"},
    {"id":"en-US-AnaNeural","name":"Ana","group":"英语(美式)","gender":"女","desc":"Clear"},
    {"id":"en-US-ChristopherNeural","name":"Christopher","group":"英语(美式)","gender":"男","desc":"Deep"},
    {"id":"en-US-EricNeural","name":"Eric","group":"英语(美式)","gender":"男","desc":"Friendly"},
    {"id":"en-US-MichelleNeural","name":"Michelle","group":"英语(美式)","gender":"女","desc":"Calm"},
    {"id":"en-US-RogerNeural","name":"Roger","group":"英语(美式)","gender":"男","desc":"Steady"},
    {"id":"en-US-SteffanNeural","name":"Steffan","group":"英语(美式)","gender":"男","desc":"Warm"},
    {"id":"en-GB-SoniaNeural","name":"Sonia","group":"英语(英式)","gender":"女","desc":"Warm"},
    {"id":"en-GB-RyanNeural","name":"Ryan","group":"英语(英式)","gender":"男","desc":"Friendly"},
    {"id":"en-GB-LibbyNeural","name":"Libby","group":"英语(英式)","gender":"女","desc":"Bright"},
    {"id":"en-GB-MaisieNeural","name":"Maisie","group":"英语(英式)","gender":"女","desc":"Soft"},
]

_AUDIO_CACHE = {}
_CACHE_MAX = 50


@app.route('/api/voices')
def get_voices():
    return jsonify(VOICES)


@app.route('/api/tts', methods=['POST'])
def tts():
    data = request.get_json(force=True)
    text = data.get('text', '').strip()
    voice = data.get('voice', 'zh-CN-XiaoxiaoNeural')
    rate = float(data.get('rate', 1.0))

    if not text:
        return Response(b'', mimetype='audio/mpeg')

    rate_str = f"{int((rate - 1) * 100):+d}%"
    cache_key = hashlib.md5(f"{text}|{voice}|{rate_str}".encode()).hexdigest()

    if cache_key in _AUDIO_CACHE:
        return Response(_AUDIO_CACHE[cache_key], mimetype='audio/mpeg')

    audio_data = asyncio.run(_synthesize(text, voice, rate_str))

    if len(_AUDIO_CACHE) >= _CACHE_MAX:
        oldest = min(_AUDIO_CACHE.keys(), key=lambda k: _AUDIO_CACHE[k][1])
        del _AUDIO_CACHE[oldest]
    _AUDIO_CACHE[cache_key] = (audio_data, time.time())

    return Response(audio_data, mimetype='audio/mpeg')


@app.route('/api/export', methods=['POST'])
def export_mp3():
    data = request.get_json(force=True)
    paragraphs = data.get('paragraphs', [])
    voice = data.get('voice', 'zh-CN-XiaoxiaoNeural')
    rate = float(data.get('rate', 1.0))
    title = data.get('title', 'audio')

    if not paragraphs:
        return Response(b'', mimetype='audio/mpeg')

    rate_str = f"{int((rate - 1) * 100):+d}%"
    full_text = '\n\n'.join(paragraphs)

    audio_data = asyncio.run(_synthesize(full_text, voice, rate_str))

    resp = Response(audio_data, mimetype='audio/mpeg')
    resp.headers['Content-Disposition'] = f'attachment; filename="{title}.mp3"'
    return resp


async def _synthesize(text, voice, rate_str):
    communicate = edge_tts.Communicate(text, voice, rate=rate_str)
    chunks = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b''.join(chunks)
