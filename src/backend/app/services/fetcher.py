"""
官方公告正文抓取层（仅允许白名单内的已知官方域名，防止 SSRF）。

支持：
- Steam 官方新闻页（store.steampowered.com/news/app/{appid}/view/{gid}）
  直接提取 data-partnereventstore 中的完整简体中文 BBCode 并转为带层级的 Markdown。
- 国服 df.qq.com 与 playdeltaforce.com 为前端 JS 动态渲染页面，返回清晰的友好引导，
  建议改用 Steam 官方中文同步公告链接或浏览器复制全文粘贴。
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import html as hmod
import json
import re
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

import httpx

ALLOWED_HOSTS = {
    "store.steampowered.com",
    "steamcommunity.com",
    "df.qq.com",
    "www.playdeltaforce.com",
    "playdeltaforce.com",
}

STEAM_HOSTS = {"store.steampowered.com", "steamcommunity.com"}
CHINA_TZ = timezone(timedelta(hours=8))

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.3",
}


class FetchError(ValueError):
    """抓取失败或目标站点不支持直接 HTTP 抓取。"""


@dataclass
class FetchedAnnouncement:
    title: str
    patch_date: str | None
    raw_content: str
    source_url: str
    image_count: int
    line_count: int
    char_count: int
    provider: str
    warnings: list[str] = field(default_factory=list)


def bbcode_to_markdown(bbcode: str) -> tuple[str, int]:
    """将 Steam 官方公告 BBCode 转为保留 #/##/### 标题层级与 ●/○/■ 列表结构的纯文本 Markdown。"""
    text = bbcode.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\u3000", " ")
    image_count = 0

    def _replace_img(_match: re.Match) -> str:
        nonlocal image_count
        image_count += 1
        return "\n[图片]\n"

    # 先处理图片与内联修饰（内联标签不插换行，避免把 [h1][b]标题[/b][/h1] 拆断）
    text = re.sub(r"\[img\b[^\]]*\].*?\[/img\]", _replace_img, text, flags=re.I | re.S)
    text = re.sub(r"\[/?(b|i|u|strike|noparse|spoiler|code)\b[^\]]*\]", "", text, flags=re.I)
    text = re.sub(r"\[url=[^\]]*\](.*?)\[/url\]", r"\1", text, flags=re.I | re.S)
    text = re.sub(r"\[/?url\]", "", text, flags=re.I)

    # 块级标题
    def _heading(level: int):
        def _fn(m: re.Match) -> str:
            inner = re.sub(r"\s+", " ", m.group(1)).strip()
            return f"\n{'#' * level} {inner}\n" if inner else "\n"

        return _fn

    text = re.sub(r"\[h1\b[^\]]*\](.*?)\[/h1\]", _heading(1), text, flags=re.I | re.S)
    text = re.sub(r"\[h2\b[^\]]*\](.*?)\[/h2\]", _heading(2), text, flags=re.I | re.S)
    text = re.sub(r"\[h3\b[^\]]*\](.*?)\[/h3\]", _heading(3), text, flags=re.I | re.S)

    # 段落与列表
    text = re.sub(r"\[p\b[^\]]*\](.*?)\[/p\]", lambda m: f"\n{m.group(1)}\n", text, flags=re.I | re.S)
    text = re.sub(r"\[\*\]", "\n- ", text)
    text = re.sub(r"\[hr\b[^\]]*\]\[/hr\]|\[hr\b[^\]]*\]", "\n", text, flags=re.I)
    text = re.sub(r"\[/?(list|ol|ul|quote|table|tr|th|td|previewyoutube|dynamiclink)\b[^\]]*\]", "\n", text, flags=re.I)

    # 清理残余的成对或未知短 BBCode（保留中文方括号如 [图片] 与游戏模式标签如 [烽火地带]）
    text = re.sub(r"\[/?[a-zA-Z]{1,16}(?:=[^\]]{0,120})?\]", "", text)
    text = hmod.unescape(text)

    lines: list[str] = []
    for raw_line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", raw_line).strip()
        if not cleaned or cleaned in ("#", "##", "###", "-"):
            continue
        lines.append(cleaned)

    return "\n".join(lines), image_count


def _ensure_steam_schinese(url: str) -> str:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if "l" not in qs:
        qs["l"] = ["schinese"]
    new_query = urlencode(qs, doseq=True)
    return urlunparse(parsed._replace(query=new_query))


def parse_steam_event_html(html_text: str, source_url: str) -> FetchedAnnouncement:
    """从 Steam 新闻详情页 HTML 中提取 data-partnereventstore JSON 并转为结构化文本。"""
    match = re.search(r'data-partnereventstore="([^"]+)"', html_text)
    if not match:
        raise FetchError("未在 Steam 页面中找到公告正文数据（data-partnereventstore），请确认链接是具体某篇公告的 /view/ 详情页。")

    try:
        store_data = json.loads(hmod.unescape(match.group(1)))
    except json.JSONDecodeError as exc:
        raise FetchError(f"Steam 公告 JSON 解析失败：{exc}") from exc

    events = store_data if isinstance(store_data, list) else store_data.get("events", [])
    if not events or not isinstance(events[0], dict):
        raise FetchError("Steam 页面返回的公告列表为空。")

    ev = events[0]
    ab = ev.get("announcement_body") or {}
    title = re.sub(r"\s+", " ", str(ab.get("headline") or ev.get("event_name") or "")).strip()
    body = str(ab.get("body") or "")
    if not body.strip():
        raise FetchError("Steam 公告正文为空。")

    patch_date: str | None = None
    ts = ab.get("posttime") or ev.get("rtime32_start_time")
    if isinstance(ts, (int, float)) and ts > 0:
        patch_date = datetime.fromtimestamp(ts, tz=CHINA_TZ).strftime("%Y-%m-%d")

    markdown_body, image_count = bbcode_to_markdown(body)
    lines = markdown_body.splitlines()
    warnings: list[str] = []
    if image_count > 0:
        warnings.append(f"原文包含 {image_count} 张图片（通常为宣传横幅，已标记为 [图片]；若图片中含数值表格，请人工核对补充）。")

    return FetchedAnnouncement(
        title=title or "未命名 Steam 官方公告",
        patch_date=patch_date,
        raw_content=markdown_body,
        source_url=source_url,
        image_count=image_count,
        line_count=len(lines),
        char_count=len(markdown_body),
        provider="steam",
        warnings=warnings,
    )


def fetch_official_announcement(url: str, *, timeout: float = 15.0) -> FetchedAnnouncement:
    cleaned = url.strip()
    if not cleaned:
        raise FetchError("请先填写官方公告链接。")

    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise FetchError("链接格式无效，请以 https:// 开头。")

    host = parsed.hostname.lower() if parsed.hostname else ""
    if host not in ALLOWED_HOSTS:
        raise FetchError(
            f"为保证安全，目前仅支持抓取白名单官方域名（{', '.join(sorted(ALLOWED_HOSTS))}）。其他来源请直接复制正文粘贴。"
        )

    if host == "df.qq.com":
        raise FetchError(
            "国服官网 df.qq.com 公告页由前端 JS 动态渲染，暂不支持直接 HTTP 抓取。建议：① 改用 Steam 官方中文同步公告链接一键拉取（与国服正文一致，自动保留标题层级）；或 ② 在浏览器打开国服公告后 Ctrl+A 复制正文粘贴到下方文本框。"
        )

    if host in ("www.playdeltaforce.com", "playdeltaforce.com"):
        raise FetchError(
            "海外官网 playdeltaforce.com 为前端动态渲染页面，暂不支持直接 HTTP 抓取；建议使用 Steam 官方公告链接一键拉取或手动复制正文粘贴。"
        )

    if host in STEAM_HOSTS:
        if not re.search(r"/news/app/\d+/view/\d+|/announcements/detail/\d+", parsed.path):
            raise FetchError("请粘贴具体某篇 Steam 公告的详情页链接（例如包含 /news/app/2507950/view/...）。")
        target_url = _ensure_steam_schinese(cleaned)
        try:
            with httpx.Client(timeout=timeout, follow_redirects=True, headers=DEFAULT_HEADERS) as client:
                resp = client.get(target_url)
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise FetchError(f"拉取 Steam 官方公告失败：{exc}") from exc
        return parse_steam_event_html(resp.text, target_url)

    raise FetchError("暂不支持该链接格式，请直接复制正文粘贴。")
