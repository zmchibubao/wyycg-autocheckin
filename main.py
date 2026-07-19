#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网易云游戏自动签到脚本
支持多账号、多种消息推送方式
环境变量方式配置，适配 GitHub Actions
"""

import os
import sys
import json
import time
import requests

# ─────────────────────────────────────────────
# 从环境变量读取配置（GitHub Actions Secrets）
# ─────────────────────────────────────────────
COOKIES      = os.environ.get('COOKIE', '').strip()
SCKEY        = os.environ.get('SCKEY', '').strip()        # ServerChan
PPKEY        = os.environ.get('PPKEY', '').strip()        # PushPlus
TELE_ID      = os.environ.get('TELEID', '').strip()       # Telegram Chat ID
TELE_TOKEN   = os.environ.get('TELETOKEN', '').strip()    # Telegram Bot Token
BARK_KEY     = os.environ.get('BARKKEY', '').strip()      # Bark (iOS推送)
DINGDING_KEY = os.environ.get('DINGKEY', '').strip()      # 钉钉机器人 WebHook

# ─────────────────────────────────────────────
# API 端点
# ─────────────────────────────────────────────
SIGN_URL    = 'https://n.cg.163.com/api/v2/sign-today'
CURRENT_URL = 'https://n.cg.163.com/api/v2/client-settings/@current'
ME_URL      = 'https://n.cg.163.com/api/v1/users/@me'

SESSION = requests.Session()
SESSION.headers.update({
    'Accept': 'application/json, text/plain, */*',
    'Accept-Encoding': 'gzip, deflate, br',
    'Accept-Language': 'zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7',
    'Connection': 'keep-alive',
    'Host': 'n.cg.163.com',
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


# ─────────────────────────────────────────────
# 签到函数
# ─────────────────────────────────────────────

def get_user_info(cookie: str) -> dict:
    """获取用户信息，用于验证 Cookie 有效性"""
    resp = SESSION.get(ME_URL, headers={'Authorization': cookie}, timeout=15)
    return resp


def do_sign(cookie: str) -> requests.Response:
    """执行签到请求"""
    resp = SESSION.post(
        SIGN_URL,
        headers={'Authorization': cookie, 'Content-Length': '0'},
        timeout=15,
    )
    return resp


def process_sign_result(resp: requests.Response, idx: int) -> tuple[bool, str]:
    """
    解析签到响应，返回 (是否成功, 消息)
    成功: status_code == 200
    今日已签: status_code == 400，body 通常为加密字符串或 JSON
    """
    code = resp.status_code
    body = resp.text.strip()

    # 尝试解析 JSON
    try:
        data = resp.json()
    except Exception:
        data = {}

    if code == 200:
        # 成功时可能返回签到天数等信息
        days = data.get('data', {}).get('signDays') if isinstance(data.get('data'), dict) else None
        extra = f'，累计签到 {days} 天' if days else ''
        return True, f'✅ 第 {idx} 个账号签到成功{extra}！'
    elif code == 400:
        # 通常是已签到
        msg_text = data.get('msg') or data.get('message') or '可能今日已签到'
        return False, f'⚠️ 第 {idx} 个账号签到失败（400）：{msg_text}'
    elif code == 401:
        return False, f'❌ 第 {idx} 个账号 Cookie 无效或已过期（401）'
    elif code == 403:
        return False, f'❌ 第 {idx} 个账号无权限（403），请检查 Cookie'
    else:
        return False, f'❌ 第 {idx} 个账号签到失败，状态码 {code}，响应：{body[:200]}'


# ─────────────────────────────────────────────
# 消息推送函数
# ─────────────────────────────────────────────

def push_serverchan(sckey: str, title: str, content: str):
    """ServerChan Turbo 推送"""
    if not sckey:
        return
    try:
        url = f'https://sctapi.ftqq.com/{sckey}.send'
        resp = requests.post(url, data={'title': title, 'desp': content}, timeout=10)
        if resp.status_code == 200:
            print('📨 ServerChan 推送成功')
        else:
            print(f'⚠️ ServerChan 推送失败，状态码：{resp.status_code}')
    except Exception as e:
        print(f'⚠️ ServerChan 推送异常：{e}')


def push_pushplus(ppkey: str, title: str, content: str):
    """PushPlus 推送"""
    if not ppkey:
        return
    try:
        url = 'https://www.pushplus.plus/send'
        data = {
            'token': ppkey,
            'title': title,
            'content': content.replace('\n', '<br>'),
            'template': 'html',
        }
        resp = requests.post(url, json=data, timeout=10)
        result = resp.json()
        if result.get('code') == 200:
            print('📨 PushPlus 推送成功')
        else:
            print(f'⚠️ PushPlus 推送失败：{result.get("msg", "")}')
    except Exception as e:
        print(f'⚠️ PushPlus 推送异常：{e}')


def push_telegram(token: str, chat_id: str, content: str):
    """Telegram Bot 推送"""
    if not token or not chat_id:
        return
    try:
        url = f'https://api.telegram.org/bot{token}/sendMessage'
        data = {'chat_id': chat_id, 'text': content, 'parse_mode': 'HTML'}
        resp = requests.post(url, json=data, timeout=15)
        if resp.status_code == 200:
            print('📨 Telegram 推送成功')
        else:
            print(f'⚠️ Telegram 推送失败，状态码：{resp.status_code}，{resp.text[:200]}')
    except Exception as e:
        print(f'⚠️ Telegram 推送异常：{e}')


def push_bark(bark_key: str, title: str, content: str):
    """Bark 推送（iOS）"""
    if not bark_key:
        return
    try:
        url = f'https://api.day.app/{bark_key}/{requests.utils.quote(title)}/{requests.utils.quote(content)}'
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            print('📨 Bark 推送成功')
        else:
            print(f'⚠️ Bark 推送失败，状态码：{resp.status_code}')
    except Exception as e:
        print(f'⚠️ Bark 推送异常：{e}')


def push_dingtalk(webhook: str, content: str):
    """钉钉机器人推送"""
    if not webhook:
        return
    try:
        data = {'msgtype': 'text', 'text': {'content': f'【网易云游戏签到】\n{content}'}}
        resp = requests.post(webhook, json=data, timeout=10)
        result = resp.json()
        if result.get('errcode') == 0:
            print('📨 钉钉推送成功')
        else:
            print(f'⚠️ 钉钉推送失败：{result.get("errmsg", "")}')
    except Exception as e:
        print(f'⚠️ 钉钉推送异常：{e}')


def push_all(title: str, content: str):
    """统一推送入口"""
    push_serverchan(SCKEY, title, content)
    push_pushplus(PPKEY, title, content)
    push_telegram(TELE_TOKEN, TELE_ID, f'<b>{title}</b>\n\n{content}')
    push_bark(BARK_KEY, title, content)
    push_dingtalk(DINGDING_KEY, content)


# ─────────────────────────────────────────────
# 主流程
# ─────────────────────────────────────────────

def main():
    if not COOKIES:
        print('❌ 未设置 COOKIE 环境变量，退出！')
        print('   请在 GitHub 仓库 Settings → Secrets and variables → Actions 中添加 COOKIE 密钥。')
        sys.exit(1)

    cookie_list = [c.strip() for c in COOKIES.split('#') if c.strip()]
    total = len(cookie_list)
    print(f'🎮 网易云游戏自动签到启动，共检测到 {total} 个账号\n{"─" * 40}')

    success_list = []
    fail_list    = []
    detail_lines = []

    for idx, cookie in enumerate(cookie_list, start=1):
        print(f'\n[账号 {idx}/{total}] 开始处理……')

        # 1. 验证 Cookie
        try:
            me_resp = get_user_info(cookie)
        except Exception as e:
            msg = f'❌ 第 {idx} 个账号网络请求失败：{e}'
            print(msg)
            fail_list.append(idx)
            detail_lines.append(msg)
            continue

        if me_resp.status_code == 401:
            msg = f'❌ 第 {idx} 个账号 Cookie 无效或已过期（401），请重新获取'
            print(msg)
            fail_list.append(idx)
            detail_lines.append(msg)
            continue
        elif me_resp.status_code != 200:
            msg = f'⚠️ 第 {idx} 个账号验证异常，状态码 {me_resp.status_code}'
            print(msg)
            # 继续尝试签到，有些情况下 @me 接口可能不稳定

        # 尝试获取用户昵称
        nickname = ''
        try:
            me_data = me_resp.json()
            nickname = me_data.get('data', {}).get('nickname') or me_data.get('data', {}).get('name', '')
        except Exception:
            pass
        if nickname:
            print(f'   用户昵称：{nickname}')

        # 2. 执行签到
        time.sleep(1)  # 避免请求过快
        try:
            sign_resp = do_sign(cookie)
        except Exception as e:
            msg = f'❌ 第 {idx} 个账号签到请求失败：{e}'
            print(msg)
            fail_list.append(idx)
            detail_lines.append(msg)
            continue

        ok, msg = process_sign_result(sign_resp, idx)
        print(f'   {msg}')
        detail_lines.append(msg)
        if ok:
            success_list.append(idx)
        else:
            fail_list.append(idx)

    # 汇总
    print(f'\n{"─" * 40}')
    print(f'✅ 签到成功：{len(success_list)}/{total}')
    print(f'❌ 签到失败：{len(fail_list)}/{total}')

    summary_title = f'网易云游戏签到报告（{len(success_list)}/{total} 成功）'
    summary_body = '\n'.join(detail_lines)
    summary_body += f'\n\n成功：{len(success_list)}  失败：{len(fail_list)}  共：{total}'

    # 推送通知
    print('\n📤 开始推送通知……')
    push_all(summary_title, summary_body)

    # 如果有失败则以非零退出，GitHub Actions 会标记 workflow 为失败
    if fail_list:
        sys.exit(1)


if __name__ == '__main__':
    main()
