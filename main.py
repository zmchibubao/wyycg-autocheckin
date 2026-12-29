#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网易云游戏自动签到脚本
支持多账号、重试、多种消息推送方式，环境变量配置，适配 GitHub Actions
"""

import os
import sys
import time
import requests

# 环境变量配置（GitHub Actions Secrets）
COOKIES      = os.environ.get('COOKIE', '').strip()
SCKEY        = os.environ.get('SCKEY', '').strip()
PPKEY        = os.environ.get('PPKEY', '').strip()
TELE_ID      = os.environ.get('TELEID', '').strip()
TELE_TOKEN   = os.environ.get('TELETOKEN', '').strip()
BARK_KEY     = os.environ.get('BARKKEY', '').strip()
DINGDING_KEY = os.environ.get('DINGKEY', '').strip()

# API 端点
SIGN_URL    = 'https://n.cg.163.com/api/v2/sign-today'
ME_URL      = 'https://n.cg.163.com/api/v2/users/@me'
CURRENT_URL = 'https://n.cg.163.com/api/v2/client-settings/@current'

RETRYABLE_STATUS = {429, 500, 502, 503, 504}

SESSION = requests.Session()
SESSION.headers.update({
    'Accept': 'application/json, text/plain, */*',
    'Accept-Encoding': 'gzip, deflate',
    'Accept-Language': 'zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7',
    'Connection': 'keep-alive',
    'Origin': 'https://cg.163.com',
    'Referer': 'https://cg.163.com/',
    'Sec-Fetch-Dest': 'empty',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'same-site',
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),
    'X-Platform': '0',
})


def request_with_retry(method: str, url: str, retries: int = 3, backoff: float = 2.0, **kwargs) -> requests.Response:
    """带重试的 HTTP 请求，应对瞬时网络抖动与 5xx/429"""
    last_exc = None
    for attempt in range(1, retries + 1):
        try:
            resp = SESSION.request(method, url, timeout=15, **kwargs)
            if resp.status_code not in RETRYABLE_STATUS or attempt == retries:
                return resp
            print(f'   [RETRY] {url} 返回 {resp.status_code}，第 {attempt}/{retries} 次重试……')
        except requests.RequestException as e:
            last_exc = e
            if attempt == retries:
                raise
            print(f'   [RETRY] {url} 请求异常：{e}，第 {attempt}/{retries} 次重试……')
        time.sleep(backoff * attempt)
    raise last_exc


def get_user_info(cookie: str) -> tuple[requests.Response, bool]:
    """验证 Cookie 有效性，优先请求 v2/@me，异常时回退至 @current"""
    headers = {'Authorization': cookie}
    resp = request_with_retry('GET', ME_URL, headers=headers)
    if resp.status_code == 200:
        return resp, True
    if resp.status_code in (401, 403):
        return resp, False
    fallback = request_with_retry('GET', CURRENT_URL, headers=headers)
    return fallback, fallback.status_code == 200


def do_sign(cookie: str) -> requests.Response:
    """执行签到请求"""
    return request_with_retry(
        'POST',
        SIGN_URL,
        headers={'Authorization': cookie, 'Content-Length': '0'},
    )


def process_sign_result(resp: requests.Response, idx: int, auth_verified: bool) -> tuple[bool, str]:
    """
    解析签到响应，返回 (是否视为成功, 日志消息)
    仅在 Cookie 已通过验证且返回 400 时将今日已签到视为成功，避免误报失败
    """
    code = resp.status_code
    body = resp.text.strip()

    try:
        data = resp.json()
    except ValueError:
        data = {}

    if code == 200:
        days = data.get('data', {}).get('signDays') if isinstance(data.get('data'), dict) else None
        extra = f'，累计签到 {days} 天' if days else ''
        return True, f'[OK] 第 {idx} 个账号签到成功{extra}'
    if code == 400:
        msg_text = data.get('msg') or data.get('message') or ''
        if auth_verified:
            detail = msg_text or f'今日已签到（响应片段：{body[:120]}）'
            return True, f'[SKIP] 第 {idx} 个账号跳过失败（400）：{detail}'
        return False, f'[FAIL] 第 {idx} 个账号签到失败（400，鉴权未确认）：{msg_text or body[:200]}'
    if code == 401:
        return False, f'[FAIL] 第 {idx} 个账号 Cookie 无效或已过期（401）'
    if code == 403:
        return False, f'[FAIL] 第 {idx} 个账号无权限（403），请检查 Cookie'
    return False, f'[FAIL] 第 {idx} 个账号签到失败，状态码 {code}，响应：{body[:200]}'


def push_serverchan(sckey: str, title: str, content: str):
    if not sckey:
        return
    try:
        resp = requests.post(f'https://sctapi.ftqq.com/{sckey}.send', data={'title': title, 'desp': content}, timeout=10)
        print('[PUSH] ServerChan 推送成功' if resp.status_code == 200 else f'[WARN] ServerChan 推送失败：{resp.status_code}')
    except requests.RequestException as e:
        print(f'[WARN] ServerChan 推送异常：{e}')


def push_pushplus(ppkey: str, title: str, content: str):
    if not ppkey:
        return
    try:
        resp = requests.post(
            'https://www.pushplus.plus/send',
            json={'token': ppkey, 'title': title, 'content': content.replace('\n', '<br>'), 'template': 'html'},
            timeout=10,
        )
        result = resp.json()
        print('[PUSH] PushPlus 推送成功' if result.get('code') == 200 else f'[WARN] PushPlus 推送失败：{result.get("msg", "")}')
    except (requests.RequestException, ValueError) as e:
        print(f'[WARN] PushPlus 推送异常：{e}')


def push_telegram(token: str, chat_id: str, content: str):
    if not token or not chat_id:
        return
    try:
        resp = requests.post(
            f'https://api.telegram.org/bot{token}/sendMessage',
            json={'chat_id': chat_id, 'text': content, 'parse_mode': 'HTML'},
            timeout=15,
        )
        print('[PUSH] Telegram 推送成功' if resp.status_code == 200 else f'[WARN] Telegram 推送失败：{resp.status_code} {resp.text[:200]}')
    except requests.RequestException as e:
        print(f'[WARN] Telegram 推送异常：{e}')


def push_bark(bark_key: str, title: str, content: str):
    if not bark_key:
        return
    try:
        url = f'https://api.day.app/{bark_key}/{requests.utils.quote(title)}/{requests.utils.quote(content)}'
        resp = requests.get(url, timeout=10)
        print('[PUSH] Bark 推送成功' if resp.status_code == 200 else f'[WARN] Bark 推送失败：{resp.status_code}')
    except requests.RequestException as e:
        print(f'[WARN] Bark 推送异常：{e}')


def push_dingtalk(webhook: str, content: str):
    if not webhook:
        return
    try:
        resp = requests.post(webhook, json={'msgtype': 'text', 'text': {'content': f'【网易云游戏签到】\n{content}'}}, timeout=10)
        result = resp.json()
        print('[PUSH] 钉钉推送成功' if result.get('errcode') == 0 else f'[WARN] 钉钉推送失败：{result.get("errmsg", "")}')
    except (requests.RequestException, ValueError) as e:
        print(f'[WARN] 钉钉推送异常：{e}')


def push_all(title: str, content: str):
    push_serverchan(SCKEY, title, content)
    push_pushplus(PPKEY, title, content)
    push_telegram(TELE_TOKEN, TELE_ID, f'<b>{title}</b>\n\n{content}')
    push_bark(BARK_KEY, title, content)
    push_dingtalk(DINGDING_KEY, content)


def main():
    if not COOKIES:
        print('[FAIL] 未设置 COOKIE 环境变量，退出')
        sys.exit(1)

    cookie_list = [c.strip() for c in COOKIES.split('#') if c.strip()]
    total = len(cookie_list)
    print(f'网易云游戏自动签到启动，共检测到 {total} 个账号')

    success_list = []
    fail_list = []
    detail_lines = []

    for idx, cookie in enumerate(cookie_list, start=1):
        print(f'\n[账号 {idx}/{total}] 开始处理')

        auth_verified = False
        try:
            me_resp, auth_verified = get_user_info(cookie)
        except requests.RequestException as e:
            msg = f'[FAIL] 第 {idx} 个账号验证请求失败：{e}'
            print(msg)
            fail_list.append(idx)
            detail_lines.append(msg)
            continue

        if me_resp.status_code in (401, 403):
            msg = f'[FAIL] 第 {idx} 个账号 Cookie 无效或已过期（{me_resp.status_code}）'
            print(msg)
            fail_list.append(idx)
            detail_lines.append(msg)
            continue
        if not auth_verified:
            print(f'   [WARN] 第 {idx} 个账号验证接口返回 {me_resp.status_code}，继续尝试签到')
        else:
            try:
                me_data = me_resp.json()
                nickname = me_data.get('data', {}).get('nickname') or me_data.get('data', {}).get('name', '')
                if nickname:
                    print(f'   用户昵称：{nickname}')
            except ValueError:
                pass

        time.sleep(1)
        try:
            sign_resp = do_sign(cookie)
        except requests.RequestException as e:
            msg = f'[FAIL] 第 {idx} 个账号签到请求失败：{e}'
            print(msg)
            fail_list.append(idx)
            detail_lines.append(msg)
            continue

        ok, msg = process_sign_result(sign_resp, idx, auth_verified)
        print(f'   {msg}')
        detail_lines.append(msg)
        if ok:
            success_list.append(idx)
        else:
            fail_list.append(idx)

    print(f'\n签到汇总：成功 {len(success_list)}/{total}，失败 {len(fail_list)}/{total}')

    summary_title = f'网易云游戏签到报告（{len(success_list)}/{total} 成功）'
    summary_body = '\n'.join(detail_lines) + f'\n\n成功：{len(success_list)}  失败：{len(fail_list)}  共：{total}'
    push_all(summary_title, summary_body)

    if fail_list:
        sys.exit(1)


if __name__ == '__main__':
    main()
