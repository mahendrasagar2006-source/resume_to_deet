from PIL import Image, ImageEnhance, ImageOps
import pytesseract

import config


if config.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD


def prepare_image(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image)
    image = image.convert("L")
    image = ImageEnhance.Contrast(image).enhance(1.6)
    return image


def extract_text_from_image_object(image: Image.Image) -> str:
    prepared = prepare_image(image)
    return pytesseract.image_to_string(prepared)


def extract_image_text(path: str) -> str:
    with Image.open(path) as image:
        return extract_text_from_image_object(image)
