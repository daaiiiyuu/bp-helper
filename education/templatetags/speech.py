from django import template

from education.speech import PHRASES, clip_url, playlist

register = template.Library()


@register.filter
def speech_url(text):
    """{{ 文字|speech_url }} → 預錄語音網址（沒有就是空字串）"""
    return clip_url(text) or ""


@register.simple_tag
def speech_phrase(name):
    """{% speech_phrase "timer_done" %} → 固定短句的預錄語音網址"""
    return clip_url(PHRASES.get(name, "")) or ""


@register.simple_tag
def speech_playlist(*texts):
    """{% speech_playlist 標題 內文 %} → 依序播放的網址（空白分隔）"""
    return playlist(texts)
