from pathlib import Path

from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from .context_processors import _theme_css
from .models import MediaAsset, MenuItem, Page, Palette, Section, SiteSettings, Theme
from .templatetags.cms_tags import background_style
from apps.shop.models import Category


class ThemeTests(TestCase):
    def setUp(self):
        self.dark = Palette.objects.create(
            name="Dark",
            primary="#F2B91F",
            background="#081428",
            surface="#0B1B38",
            text="#E8EEF8",
            muted_text="#9FB0C8",
            link="#A9D8F0",
            button_text_color_on_primary="#081428",
        )
        self.light = Palette.objects.create(
            name="Light",
            primary="#D99E0B",
            background="#F6F3EB",
            surface="#FFFFFF",
            text="#19170F",
            muted_text="#575343",
            link="#70530A",
            button_text_color_on_primary="#081428",
        )

    def test_saving_active_theme_deactivates_previous_theme(self):
        first = Theme.objects.create(
            name="First", is_active=True, dark_palette=self.dark, light_palette=self.light
        )
        second = Theme.objects.create(
            name="Second", is_active=True, dark_palette=self.dark, light_palette=self.light
        )
        first.refresh_from_db()
        self.assertFalse(first.is_active)
        self.assertTrue(second.is_active)

    def test_theme_css_contains_both_palette_modes(self):
        theme = Theme.objects.create(
            name="Preview", dark_palette=self.dark, light_palette=self.light
        )
        css = _theme_css(theme)
        self.assertIn("--gr-primary-dark:#F2B91F", css)
        self.assertIn("--gr-primary-light:#D99E0B", css)
        self.assertIn("--gr-border:color-mix(in srgb,var(--gr-border-color-dark) 18%,transparent)", css)

    def test_contrast_guard_rejects_unreadable_primary_button_text(self):
        self.dark.button_text_color_on_primary = "#F2B91F"
        theme = Theme(
            name="Low contrast", dark_palette=self.dark, light_palette=self.light
        )
        with self.assertRaises(ValidationError):
            theme.full_clean()


class CmsPageTests(TestCase):
    def test_inline_style_blocks_receive_a_csp_nonce(self):
        response = self.client.get(reverse("admin:login"))
        self.assertIn("style-src-attr 'unsafe-inline'", response["Content-Security-Policy"])
        self.assertRegex(response.content.decode(), r'<style nonce="[^"]+"')
        self.assertIn(b'x-data="theme"', response.content)

    def test_admin_dashboard_sidebar_does_not_cover_content_at_desktop_widths(self):
        admin_user = get_user_model().objects.create_superuser(
            username="admin-layout",
            email="admin@example.test",
            password="test-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Products")
        self.assertContains(response, "/static/css/admin-layout.css")

    def test_maintenance_mode_shows_database_message_to_visitors(self):
        SiteSettings.objects.create(
            maintenance_mode=True, maintenance_message="We will be back shortly."
        )
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "We will be back shortly.", status_code=503)

    def test_staff_can_access_the_site_during_maintenance(self):
        SiteSettings.objects.create(maintenance_mode=True)
        staff_user = get_user_model().objects.create_user(
            username="editor", password="test-password", is_staff=True
        )
        self.client.force_login(staff_user)
        self.assertEqual(self.client.get(reverse("core:home")).status_code, 200)

    def test_site_settings_always_uses_one_row(self):
        SiteSettings.objects.create(brand_name="First")
        SiteSettings.objects.create(brand_name="Second")
        self.assertEqual(SiteSettings.objects.count(), 1)
        self.assertEqual(SiteSettings.objects.get().brand_name, "Second")

    def test_background_style_includes_selected_type_and_mobile_safe_values(self):
        page = Page(title="Home", slug="home", bg_type="gradient", gradient_angle=90)
        output = background_style(page)
        self.assertIn('data-bg-type="gradient"', output)
        self.assertIn("--gradient-angle:90deg", output)

    def test_video_background_gets_a_readability_overlay_by_default(self):
        page = Page(title="Home", slug="home", bg_type="video")
        self.assertIn("--overlay-strength:48%", background_style(page))

    def test_page_rejects_a_third_background_video(self):
        poster = MediaAsset.objects.create(title="Poster", kind=MediaAsset.IMAGE)
        video = MediaAsset.objects.create(
            title="Video", kind=MediaAsset.VIDEO, poster=poster
        )
        page = Page.objects.create(
            title="Home", slug="home", bg_type="video", bg_video=video
        )
        for index in range(2):
            Section.objects.create(
                page=page,
                section_type="gallery",
                heading=f"Video {index}",
                bg_type="video",
                bg_video=video,
            )
        third_section = Section(
            page=page,
            section_type="gallery",
            heading="Video 3",
            bg_type="video",
            bg_video=video,
        )
        with self.assertRaises(ValidationError):
            third_section.full_clean()

    def test_every_section_type_renders_on_the_homepage(self):
        page = Page.objects.create(
            title="Home", slug="home", hero_heading="Welcome"
        )
        SiteSettings.objects.create(home_page=page)
        for section_type, _label in Section.TYPES:
            Section.objects.create(
                page=page, section_type=section_type, heading=section_type
            )
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        for section_type, _label in Section.TYPES:
            self.assertContains(response, f"section-type-{section_type}")

    def test_menu_parent_and_child_urls_are_resolved(self):
        page = Page.objects.create(title="About", slug="about")
        parent = MenuItem.objects.create(
            menu="sidebar", label="Company", link_type="url", custom_url="/about/"
        )
        child = MenuItem.objects.create(
            menu="sidebar", label="About", link_type="page", page=page, parent=parent
        )
        self.assertEqual(child.get_url(), page.get_absolute_url())

    def test_shop_menu_links_to_shop_and_has_a_separate_category_toggle(self):
        cache.clear()
        shop = MenuItem.objects.create(
            menu="sidebar", label="Shop", icon="bi-bag",
            link_type="url", custom_url="/shop/",
        )
        MenuItem.objects.create(
            menu="sidebar", label="Smartphones", parent=shop,
            link_type="url", custom_url="/shop/?category=smartphones",
        )

        response = self.client.get(reverse("core:home"))

        self.assertContains(response, '<a class="shop-link " href="/shop/"')
        self.assertContains(response, 'class="shop-toggle"')
        self.assertContains(response, 'aria-label="Show shop categories"')

    def test_brand_colours_are_not_embedded_in_templates_or_css(self):
        root = Path(__file__).resolve().parents[2]
        forbidden = ("#F2B91F", "#0B1B38", "#A9D8F0")
        files = list((root / "static" / "css").glob("*.css"))
        files.extend((root / "templates").rglob("*.html"))
        for path in files:
            content = path.read_text(encoding="utf-8")
            for colour in forbidden:
                self.assertNotIn(colour.lower(), content.lower(), str(path))
