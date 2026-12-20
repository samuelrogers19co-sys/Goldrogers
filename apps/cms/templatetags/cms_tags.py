import re
import logging
import nh3
from django import template
from django.template import Context, TemplateDoesNotExist, loader
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

register = template.Library()
logger = logging.getLogger(__name__)


@register.simple_tag
def background_style(obj):
    if not obj:
        return ""
    color = obj.bg_color if re.fullmatch(r"#[0-9A-Fa-f]{6}", obj.bg_color or "") else "transparent"
    overlay = obj.overlay_color if re.fullmatch(r"#[0-9A-Fa-f]{6}", obj.overlay_color or "") else "#081428"
    gradient_from = obj.gradient_from if re.fullmatch(r"#[0-9A-Fa-f]{6}", obj.gradient_from or "") else "#081428"
    gradient_to = obj.gradient_to if re.fullmatch(r"#[0-9A-Fa-f]{6}", obj.gradient_to or "") else "#12284D"
    overlay_opacity = min(int(obj.overlay_opacity), 90)
    if obj.bg_type in {"image", "video"} and overlay_opacity == 0:
        overlay_opacity = 48
    style = (
        f"--background-color:{color};--gradient-from:{gradient_from};--gradient-to:{gradient_to};"
        f"--gradient-angle:{int(obj.gradient_angle)}deg;--background-position:{conditional_escape(obj.bg_position)};"
        f"--background-size:{conditional_escape(obj.bg_size)};--background-blur:{int(obj.blur_px)}px;"
        f"--overlay-color:{overlay};--overlay-opacity:{overlay_opacity / 100:.2f};--overlay-strength:{overlay_opacity}%;"
        f"--glass-opacity:{min(int(obj.glass_opacity), 100) / 100:.2f};--glass-blur:{min(int(obj.glass_blur), 30)}px;"
    )
    for field, variable in (("card_color", "card-color"), ("text_color", "card-text"), ("border_color", "card-border")):
        value = getattr(obj, field, "")
        if value and re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
            style += f"--{variable}:{value};"
    return mark_safe(f'style="{style}" data-bg-type="{conditional_escape(obj.bg_type)}" data-parallax="{str(bool(obj.parallax)).lower()}"')


@register.filter
def clean_html(value):
    return mark_safe(nh3.clean(value or "", tags={"p", "br", "strong", "em", "ul", "ol", "li", "a", "h2", "h3", "blockquote"}, attributes={"a": {"href", "title", "target", "rel"}}))


@register.filter
def background_url(media):
    if media and media.file:
        return media.file.url
    return ""


@register.simple_tag(takes_context=True)
def render_cms_section(context, section):
    try:
        template = loader.get_template("cms/section.html")
        return mark_safe(template.render({**context.flatten(), "section": section}))
    except Exception:
        logger.exception("Could not render CMS section %s", section.pk)
        return ""
