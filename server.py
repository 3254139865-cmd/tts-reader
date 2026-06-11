import asyncio
import hashlib
import os
import time
import edge_tts
from flask import Flask, request, Response, jsonify, send_from_directory

app = Flask(__name__)

VOICES = [
    # 中文普通话
    {"id":"zh-CN-XiaoxiaoNeural","name":"晓晓","group":"中文普通话","gender":"女","desc":"活泼温暖"},
    {"id":"zh-CN-YunxiNeural","name":"云希","group":"中文普通话","gender":"男","desc":"沉稳磁性"},
    {"id":"zh-CN-YunjianNeural","name":"云健","group":"中文普通话","gender":"男","desc":"阳光运动"},
    {"id":"zh-CN-XiaoyiNeural","name":"晓伊","group":"中文普通话","gender":"女","desc":"温柔知性"},
    {"id":"zh-CN-YunyangNeural","name":"云扬","group":"中文普通话","gender":"男","desc":"新闻播音"},
    {"id":"zh-CN-XiaochenNeural","name":"晓辰","group":"中文普通话","gender":"女","desc":"自然亲切"},
    {"id":"zh-CN-XiaohanNeural","name":"晓涵","group":"中文普通话","gender":"女","desc":"知性优雅"},
    {"id":"zh-CN-XiaomengNeural","name":"晓萌","group":"中文普通话","gender":"女","desc":"少女清甜"},
    {"id":"zh-CN-XiaoshuangNeural","name":"晓双","group":"中文普通话","gender":"女","desc":"童声可爱"},
    # 粤语
    {"id":"zh-HK-HiuMaanNeural","name":"曉曼","group":"粤语","gender":"女","desc":"温柔"},
    {"id":"zh-HK-HiuGaaiNeural","name":"曉佳","group":"粤语","gender":"女","desc":"活泼"},
    {"id":"zh-HK-WanLungNeural","name":"雲龍","group":"粤语","gender":"男","desc":"沉稳"},
    # 台湾国语
    {"id":"zh-TW-HsiaoChenNeural","name":"曉臻","group":"台湾国语","gender":"女","desc":"自然"},
    {"id":"zh-TW-HsiaoYuNeural","name":"曉雨","group":"台湾国语","gender":"女","desc":"温柔"},
    {"id":"zh-TW-YunJheNeural","name":"雲哲","group":"台湾国语","gender":"男","desc":"沉稳"},
    # 英语美式
    {"id":"en-US-JennyNeural","name":"Jenny","group":"英语(美式)","gender":"女","desc":"Friendly"},
    {"id":"en-US-AriaNeural","name":"Aria","group":"英语(美式)","gender":"女","desc":"Warm"},
    {"id":"en-US-GuyNeural","name":"Guy","group":"英语(美式)","gender":"男","desc":"Professional"},
    {"id":"en-US-AnaNeural","name":"Ana","group":"英语(美式)","gender":"女","desc":"Clear"},
    {"id":"en-US-ChristopherNeural","name":"Christopher","group":"英语(美式)","gender":"男","desc":"Deep"},
    {"id":"en-US-EricNeural","name":"Eric","group":"英语(美式)","gender":"男","desc":"Friendly"},
    {"id":"en-US-MichelleNeural","name":"Michelle","group":"英语(美式)","gender":"女","desc":"Calm"},
    {"id":"en-US-RogerNeural","name":"Roger","group":"英语(美式)","gender":"男","desc":"Steady"},
    {"id":"en-US-SteffanNeural","name":"Steffan","group":"英语(美式)","gender":"男","desc":"Warm"},
    # 英语英式
    {"id":"en-GB-SoniaNeural","name":"Sonia","group":"英语(英式)","gender":"女","desc":"Warm"},
    {"id":"en-GB-RyanNeural","name":"Ryan","group":"英语(英式)","gender":"男","desc":"Friendly"},
    {"id":"en-GB-LibbyNeural","name":"Libby","group":"英语(英式)","gender":"女","desc":"Bright"},
    {"id":"en-GB-MaisieNeural","name":"Maisie","group":"英语(英式)","gender":"女","desc":"Soft"},
]

# Simple in-memory audio cache (keyed by text+voice+rate hash)
_AUDIO_CACHE = {}
_CACHE_MAX = 50


@app.route('/')
def index():
    return send_from_directory('.', 'index.html')


@app.route('/<path:filename>')
def static_files(filename):
    return send_from_directory('.', filename)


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

    # Cache it
    if len(_AUDIO_CACHE) >= _CACHE_MAX:
        # Evict oldest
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


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
