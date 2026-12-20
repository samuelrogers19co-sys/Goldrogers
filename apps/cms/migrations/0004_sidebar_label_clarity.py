from django.db import migrations


def rename_default_sidebar_labels(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    database = schema_editor.connection.alias
    labels = (
        ("/services/quote/", "Request a Quote", "Get a Quote"),
        ("/checkout/", "Request Delivery", "Order / Checkout"),
    )
    for path, old_label, new_label in labels:
        MenuItem.objects.using(database).filter(
            menu="sidebar",
            custom_url=path,
            label=old_label,
        ).update(label=new_label)


def restore_default_sidebar_labels(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    database = schema_editor.connection.alias
    labels = (
        ("/services/quote/", "Get a Quote", "Request a Quote"),
        ("/checkout/", "Order / Checkout", "Request Delivery"),
    )
    for path, new_label, old_label in labels:
        MenuItem.objects.using(database).filter(
            menu="sidebar",
            custom_url=path,
            label=new_label,
        ).update(label=old_label)


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0003_theme_bg_color_theme_bg_image_theme_bg_image_mobile_and_more"),
    ]

    operations = [
        migrations.RunPython(rename_default_sidebar_labels, restore_default_sidebar_labels),
    ]
