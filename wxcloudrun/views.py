import json
import logging
import subprocess

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from wxcloudrun.models import Counters


logger = logging.getLogger('log')


def index(request, _):
    """
    获取主页

     `` request `` 请求对象
    """

    return render(request, 'index.html')


def counter(request, _):
    """
    获取当前计数

     `` request `` 请求对象
    """

    rsp = JsonResponse({'code': 0, 'errorMsg': ''}, json_dumps_params={'ensure_ascii': False})
    if request.method == 'GET' or request.method == 'get':
        rsp = get_count()
    elif request.method == 'POST' or request.method == 'post':
        rsp = update_count(request)
    else:
        rsp = JsonResponse({'code': -1, 'errorMsg': '请求方式错误'},
                            json_dumps_params={'ensure_ascii': False})
    logger.info('response result: {}'.format(rsp.content.decode('utf-8')))
    return rsp


def get_count():
    """
    获取当前计数
    """

    try:
        data = Counters.objects.get(id=1)
    except Counters.DoesNotExist:
        return JsonResponse({'code': 0, 'data': 0},
                    json_dumps_params={'ensure_ascii': False})
    return JsonResponse({'code': 0, 'data': data.count},
                        json_dumps_params={'ensure_ascii': False})


def update_count(request):
    """
    更新计数，自增或者清零

    `` request `` 请求对象
    """

    logger.info('update_count req: {}'.format(request.body))

    body_unicode = request.body.decode('utf-8')
    body = json.loads(body_unicode)

    if 'action' not in body:
        return JsonResponse({'code': -1, 'errorMsg': '缺少action参数'},
                            json_dumps_params={'ensure_ascii': False})

    if body['action'] == 'inc':
        try:
            data = Counters.objects.get(id=1)
        except Counters.DoesNotExist:
            data = Counters()
        data.id = 1
        data.count += 1
        data.save()
        return JsonResponse({'code': 0, "data": data.count},
                    json_dumps_params={'ensure_ascii': False})
    elif body['action'] == 'clear':
        try:
            data = Counters.objects.get(id=1)
            data.delete()
        except Counters.DoesNotExist:
            logger.info('record not exist')
        return JsonResponse({'code': 0, 'data': 0},
                    json_dumps_params={'ensure_ascii': False})
    else:
        return JsonResponse({'code': -1, 'errorMsg': 'action参数错误'},
                    json_dumps_params={'ensure_ascii': False})


@csrf_exempt
def parse_video(request):
    """
    解析视频链接，获取视频信息和可用格式

    POST 参数: {"url": "视频链接"}
    返回: {"code": 0, "data": {title, duration, thumbnail, formats, ...}}
    """
    if request.method != 'POST':
        return JsonResponse({'code': -1, 'errorMsg': '仅支持POST请求'},
                            json_dumps_params={'ensure_ascii': False})

    try:
        body = json.loads(request.body.decode('utf-8'))
    except json.JSONDecodeError:
        return JsonResponse({'code': -1, 'errorMsg': '请求体格式错误'},
                            json_dumps_params={'ensure_ascii': False})

    url = body.get('url', '')
    if not url:
        return JsonResponse({'code': -1, 'errorMsg': '缺少url参数'},
                            json_dumps_params={'ensure_ascii': False})

    try:
        # 使用 yt-dlp --dump-json 提取视频信息（不下载）
        result = subprocess.run(
            ['yt-dlp', '--dump-json', '--no-download', url],
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode != 0:
            return JsonResponse({'code': -1, 'errorMsg': f'解析失败: {result.stderr.strip()}'},
                                json_dumps_params={'ensure_ascii': False})

        info = json.loads(result.stdout.strip())

        # 提取概要信息
        data = {
            'title': info.get('title', ''),
            'duration': info.get('duration', 0),
            'thumbnail': info.get('thumbnail', ''),
            'description': (info.get('description', '') or '')[:500],
            'uploader': info.get('uploader', ''),
            'upload_date': info.get('upload_date', ''),
            'webpage_url': info.get('webpage_url', url),
            'formats': [],
        }

        # 提取可用格式列表
        for fmt in info.get('formats', []):
            if fmt.get('url'):
                data['formats'].append({
                    'format_id': fmt.get('format_id', ''),
                    'ext': fmt.get('ext', ''),
                    'resolution': fmt.get('resolution', '')
                                   or f"{fmt.get('width', '?')}x{fmt.get('height', '?')}",
                    'filesize': fmt.get('filesize') or fmt.get('filesize_approx'),
                    'vcodec': fmt.get('vcodec', 'none'),
                    'acodec': fmt.get('acodec', 'none'),
                    'tbr': fmt.get('tbr'),
                })

        return JsonResponse({'code': 0, 'data': data},
                            json_dumps_params={'ensure_ascii': False})

    except subprocess.TimeoutExpired:
        return JsonResponse({'code': -1, 'errorMsg': '解析超时（120秒）'},
                            json_dumps_params={'ensure_ascii': False})
    except json.JSONDecodeError:
        return JsonResponse({'code': -1, 'errorMsg': '视频信息解析失败'},
                            json_dumps_params={'ensure_ascii': False})
    except Exception as e:
        logger.exception('parse_video error')
        return JsonResponse({'code': -1, 'errorMsg': f'服务器内部错误: {str(e)}'},
                            json_dumps_params={'ensure_ascii': False})
