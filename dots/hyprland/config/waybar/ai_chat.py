"""Local image preparation and in-memory context for the DeepSeek drawer."""
import base64
import io
from pathlib import Path

from translator import MAX_IMAGE_BYTES, MAX_IMAGE_PIXELS, TranslationError, deepseek_completion

MAX_TEXT = 32000
MAX_TURNS = 12
MAX_CONTEXT_IMAGES = 4


def prepare_image(source):
    """Return a metadata-free inline image and a small RGB preview, never a path."""
    from PIL import Image, ImageOps
    try:
        if isinstance(source, Path):
            if not source.is_file():
                raise TranslationError('Choose a local image file.')
            with source.open('rb') as stream:
                source = stream.read(MAX_IMAGE_BYTES + 1)
        if len(source) > MAX_IMAGE_BYTES:
            raise TranslationError('Choose an image smaller than 32 MiB.')
        with Image.open(io.BytesIO(source), formats=('PNG', 'JPEG', 'WEBP', 'GIF', 'BMP', 'TIFF')) as raw:
            if raw.width * raw.height > MAX_IMAGE_PIXELS:
                raise TranslationError('Image is too large. Try a smaller crop.')
            raw.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            rgba = ImageOps.exif_transpose(raw).convert('RGBA')
            image = Image.new('RGB', rgba.size, 'white')
            image.paste(rgba, mask=rgba.getchannel('A'))
    except (OSError, ValueError, Image.DecompressionBombError):
        raise TranslationError('Could not open this image. Try a PNG or JPEG.') from None
    encoded = io.BytesIO()
    image.save(encoded, 'JPEG', quality=92, subsampling=0)
    url = image_url(encoded.getvalue())
    image.thumbnail((128, 80), Image.Resampling.LANCZOS)
    return url, image.size, image.tobytes()


IMAGE_PREFIX = 'data:image/jpeg;base64,'


def image_url(data):
    return IMAGE_PREFIX + base64.b64encode(data).decode('ascii')


def preview(data):
    from PIL import Image
    with Image.open(io.BytesIO(data), formats=('JPEG',)) as image:
        if max(image.size) > 2048:
            raise ValueError('Invalid stored image size')
        image.thumbnail((128, 80), Image.Resampling.LANCZOS)
        return image.size, image.convert('RGB').tobytes()


def user_message(text, image_url):
    if len(text) > MAX_TEXT:
        raise TranslationError(f'Keep messages under {MAX_TEXT:,} characters.')
    if not text.strip() and not image_url:
        raise TranslationError('Type a message or attach an image.')
    content = text
    if image_url:
        content = []
        if text.strip():
            content.append({'type': 'text', 'text': text})
        content.append({'type': 'image_url', 'image_url': {'url': image_url}})
    return {'role': 'user', 'content': content}


def reply(history, text, image_url):
    """Keep the API context independent of the full local transcript."""
    messages = history[-2 * MAX_TURNS:] + [user_message(text, image_url)]
    while sum(isinstance(m['content'], list) for m in messages) > MAX_CONTEXT_IMAGES:
        del messages[:2]
    answer = deepseek_completion(messages, timeout=90)
    return messages + [{'role': 'assistant', 'content': answer}]
