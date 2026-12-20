from io import BytesIO
from django.core.files.base import ContentFile
from PIL import Image, ImageOps


def process_image_field(field):
    if not field or field.name.lower().endswith(".webp"):
        return False
    try:
        field.open("rb")
        image = Image.open(field)
        image = ImageOps.exif_transpose(image).convert("RGB")
        buffer = BytesIO()
        image.save(buffer, "WEBP", quality=82)
        name = field.name.rsplit(".", 1)[0] + ".webp"
        field.save(name, ContentFile(buffer.getvalue()), save=False)
        return True
    except (OSError, ValueError):
        return False
