import re

from django.core.cache import cache
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils import timezone

from .models import MenuItem, SiteSettings, Theme
from apps.shop.models import Category


PALETTE_VARIABLES = {
    "primary": "primary",
    "secondary": "secondary",
    "background": "background",
    "surface": "surface",
    "text": "text",
    "muted_text": "text-muted",
    "border": "border-color",
    "link": "link",
    "success": "success",
    "warning": "warning",
    "danger": "danger",
    "button_text_color_on_primary": "button-text",
}


def _theme_css(theme):
    aliases = {
        "primary": "gr-gold", "secondary": "gr-ice", "background": "gr-navy-900",
        "surface": "gr-navy-800", "text": "gr-text", "muted_text": "gr-text-muted",
        "link": "gr-link", "success": "gr-success", "warning": "gr-warning",
        "danger": "gr-danger", "button_text_color_on_primary": "gr-button-text",
    }
    if theme:
        palettes = (("dark", theme.dark_palette), ("light", theme.light_palette))
    else:
        palettes = (
            ("dark", {"primary": "#F2B91F", "secondary": "#A9D8F0", "background": "#081428", "surface": "#0B1B38", "text": "#E8EEF8", "muted_text": "#9FB0C8", "border": "#FFFFFF", "link": "#A9D8F0", "success": "#58D68D", "warning": "#F2B91F", "danger": "#FF7A7A", "button_text_color_on_primary": "#081428"}),
            ("light", {"primary": "#F2B91F", "secondary": "#6FB6DE", "background": "#EEF5FB", "surface": "#FFFFFF", "text": "#081428", "muted_text": "#4C627C", "border": "#081428", "link": "#23658D", "success": "#18794E", "warning": "#9A6800", "danger": "#B42318", "button_text_color_on_primary": "#081428"}),
        )
    values = []
    aliases_by_mode = {"dark": [], "light": []}
    for mode, palette in palettes:
        for field, css_name in PALETTE_VARIABLES.items():
            color = getattr(palette, field) if not isinstance(palette, dict) else palette[field]
            values.append(f"--gr-{css_name}-{mode}:{color}")
        aliases_by_mode[mode] = [f"--{alias}:var(--gr-{field}-{mode})" for field, alias in aliases.items()]
        aliases_by_mode[mode].append(f"--gr-border:color-mix(in srgb,var(--gr-border-color-{mode}) 18%,transparent)")
    if theme:
        values.extend([
            f"--gr-radius:{theme.radius_px}px",
            f"--gr-glass-blur:{theme.glass_default_blur}px",
            f"--gr-glass-opacity:{theme.glass_default_opacity / 100:.2f}",
            f"--gr-heading-font:'{theme.heading_font}'",
            f"--gr-body-font:'{theme.body_font}'",
            f"--gr-base-font-size:{theme.base_font_size}px",
            f"--sidebar-tint:{theme.sidebar_tint}",
            f"--sidebar-opacity:{theme.sidebar_opacity / 100:.2f}",
            f"--sidebar-blur:{theme.sidebar_blur}px",
            f"--sidebar-glow:{theme.sidebar_glow_color}",
            f"--sidebar-active:{theme.sidebar_active_pill_color}",
            f"--sidebar-width:{theme.sidebar_width_expanded}px",
            f"--sidebar-collapsed-width:{theme.sidebar_width_collapsed}px",
        ])
        custom_css = theme.custom_css.strip()
    else:
        values.extend(["--gr-radius:16px", "--gr-glass-blur:16px", "--gr-glass-opacity:.08", "--gr-heading-font:'Poppins'", "--gr-body-font:'Inter'", "--gr-base-font-size:16px", "--sidebar-tint:#0B1B38", "--sidebar-opacity:.82", "--sidebar-blur:16px", "--sidebar-glow:#F2B91F", "--sidebar-active:#FFFFFF", "--sidebar-width:270px", "--sidebar-collapsed-width:72px"])
        custom_css = ""
    values.extend(aliases_by_mode["dark"])
    light_vars = ";".join(aliases_by_mode["light"])
    values.extend(["--gr-glass:color-mix(in srgb,var(--gr-navy-800) calc(var(--gr-glass-opacity)*100%),transparent)", "--gr-glass-border:var(--gr-border)"])
    custom = f"\n{custom_css}" if custom_css else ""
    return mark_safe(f":root{{{';'.join(values)}}}html[data-theme='light']{{{light_vars};color-scheme:light}}{custom}")


def cms_context(request):
    site_settings = cache.get("cms_site_settings")
    if site_settings is None:
        site_settings = SiteSettings.load()
        if site_settings.pk:
            cache.set("cms_site_settings", site_settings, 300)
    preview_id = request.GET.get("preview_theme")
    theme = None
    if preview_id and request.user.is_staff:
        theme = Theme.objects.filter(pk=preview_id).select_related("dark_palette", "light_palette").first()
    if theme is None:
        theme = cache.get("cms_active_theme")
        if theme is None:
            theme = Theme.objects.filter(is_active=True).select_related("dark_palette", "light_palette").first()
            if theme:
                cache.set("cms_active_theme", theme, 300)
    if preview_id and request.user.is_staff:
        css = _theme_css(theme)
    else:
        css = cache.get("cms_active_theme_css")
        if css is None:
            css = _theme_css(theme)
            cache.set("cms_active_theme_css", css, 300)
    labels = site_settings.get_labels()
    menus = cache.get("cms_menus")
    if menus is None:
        menus = {
            "sidebar": list(MenuItem.objects.filter(menu="sidebar", is_visible=True, parent__isnull=True).prefetch_related("children").select_related("page", "category", "product")),
            "footer": list(MenuItem.objects.filter(menu="footer", is_visible=True, parent__isnull=True).select_related("page", "category", "product")),
            "topbar": list(MenuItem.objects.filter(menu="topbar", is_visible=True, parent__isnull=True).select_related("page", "category", "product")),
        }
        cache.set("cms_menus", menus, 300)
    roots = menus["sidebar"]
    sidebar_groups = []
    group_map = {}
    for item in roots:
        group_name = item.group_label or ""
        if group_name not in group_map:
            group_map[group_name] = {"label": group_name, "items": []}
            sidebar_groups.append(group_map[group_name])
        children = [
            {"label": child.label, "url": child.get_url(site_settings.whatsapp_number), "icon": child.icon, "badge": child.badge}
            for child in item.children.all() if child.is_visible
        ]
        if item.label.casefold() == "shop" and site_settings.auto_categories_in_shop_menu and not children:
            children = [{"label": category.name, "url": category.get_absolute_url(), "icon": "", "badge": "none"} for category in Category.objects.filter(active=True)]
        group_map[group_name]["items"].append({
            "label": item.label,
            "url": item.get_url(site_settings.whatsapp_number),
            "icon": item.icon,
            "badge": item.badge,
            "badge_text": item.badge_text,
            "new_tab": item.open_in_new_tab,
            "children": children,
            "is_shop": bool(children and item.label.casefold() == "shop"),
        })
    if not sidebar_groups:
        sidebar_groups = [{
            "label": labels["main_menu"],
            "items": [
                {"label": labels["home"], "url": reverse("core:home"), "icon": "bi-house", "badge": "none", "badge_text": "", "new_tab": False, "children": [], "is_shop": False},
                {"label": labels["services"], "url": reverse("services:list"), "icon": "bi-grid", "badge": "none", "badge_text": "", "new_tab": False, "children": [], "is_shop": False},
                {"label": labels["request_quote"], "url": reverse("services:quote"), "icon": "bi-chat-square-text", "badge": "none", "badge_text": "", "new_tab": False, "children": [], "is_shop": False},
                {"label": labels["shop"], "url": reverse("shop:list"), "icon": "bi-bag", "badge": "none", "badge_text": "", "new_tab": False, "children": [], "is_shop": True},
                {"label": labels["cart"], "url": reverse("cart:detail"), "icon": "bi-cart3", "badge": "cart", "badge_text": "", "new_tab": False, "children": [], "is_shop": False},
                {"label": labels["delivery"], "url": reverse("orders:checkout"), "icon": "bi-truck", "badge": "none", "badge_text": "", "new_tab": False, "children": [], "is_shop": False},
            ],
        }]
        shop = sidebar_groups[0]["items"][3]
        if site_settings.auto_categories_in_shop_menu:
            shop["children"] = [
                {"label": category.name, "url": category.get_absolute_url(), "icon": "", "badge": "none"}
                for category in Category.objects.filter(active=True)
            ]
            shop["is_shop"] = bool(shop["children"])
    if not menus["footer"]:
        menus["footer"] = [
            {"label": labels["about"], "url": reverse("core:about")},
            {"label": labels["contact"], "url": reverse("core:contact")},
        ]
    now = timezone.now()
    announcement_active = (
        site_settings.announcement_enabled
        and bool(site_settings.announcement_text)
        and (site_settings.announcement_start is None or site_settings.announcement_start <= now)
        and (site_settings.announcement_end is None or site_settings.announcement_end >= now)
    )
    announcement_bg = site_settings.announcement_bg if re.fullmatch(r"#[0-9A-Fa-f]{6}", site_settings.announcement_bg or "") else "#F2B91F"
    announcement_text_color = site_settings.announcement_text_color if re.fullmatch(r"#[0-9A-Fa-f]{6}", site_settings.announcement_text_color or "") else "#081428"
    return {
        "site_settings": site_settings,
        "active_theme": theme,
        "theme_css": css,
        "cms_menus": menus,
        "cms_sidebar_groups": sidebar_groups,
        "cms_preview_mode": bool(preview_id and request.user.is_staff),
        "labels": labels,
        "announcement_active": announcement_active,
        "announcement_bg": announcement_bg,
        "announcement_text_color": announcement_text_color,
        "request": request,
    }
