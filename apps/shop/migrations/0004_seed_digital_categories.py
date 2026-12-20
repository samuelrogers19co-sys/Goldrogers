from django.db import migrations


DIGITAL_CATEGORIES = [
    (
        "Software & Apps",
        "software-apps",
        "Explore software and apps created by Gold Rogers or shared with a clear licence. Check platform, version and source details before choosing.",
    ),
    (
        "Productivity Templates",
        "templates",
        "Browse practical spreadsheet and document templates for personal and business workflows. Each listing identifies its formats, compatibility and licence.",
    ),
    (
        "Dashboards & Analytics",
        "dashboards",
        "Explore dashboard and analytics resources designed to help organize and understand data. Review the supported platform, required inputs and licence before choosing.",
    ),
    (
        "Design Assets",
        "design-assets",
        "Find digital design resources and assets with clear file-format and licence information. Confirm compatibility with your tools before choosing.",
    ),
    (
        "Website Themes & Plugins",
        "themes-plugins",
        "Browse website themes and plugins with compatibility and version details. Verify the supported platform and licence terms before installing.",
    ),
    (
        "Ebooks & Guides",
        "ebooks",
        "Discover downloadable guides and reference materials for digital work and business tasks. Product pages state file formats and licence details.",
    ),
    (
        "AI Prompts & Tools",
        "ai-tools",
        "Explore AI prompts and tools for common creative and productivity tasks. Check platform requirements and permitted use before use.",
    ),
]


def create_digital_categories(apps, schema_editor):
    Category = apps.get_model("shop", "Category")
    database = schema_editor.connection.alias
    for index, (name, slug, description) in enumerate(DIGITAL_CATEGORIES):
        Category.objects.using(database).get_or_create(
            slug=slug,
            defaults={
                "name": name,
                "description": description,
                "order": 10 + index,
                "active": True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0003_product_affiliate_disclosure_product_button_text_and_more"),
    ]

    operations = [
        migrations.RunPython(create_digital_categories, migrations.RunPython.noop),
    ]
