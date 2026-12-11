"""Cyrillic-capable fonts for local pose review captions."""
from functools import lru_cache

from PIL import ImageFont


@lru_cache(maxsize=16)
def review_font(size, bold=True):
    names = (('Arial Bold.ttf', 'arialbd.ttf', 'LiberationSans-Bold.ttf', 'DejaVuSans-Bold.ttf')
             if bold else ('Arial.ttf', 'arial.ttf', 'LiberationSans-Regular.ttf', 'DejaVuSans.ttf'))
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise OSError('Install Arial, Liberation Sans or DejaVu Sans with regular and bold faces for pose reviews.')


@lru_cache(maxsize=128)
def joint_caption(count, width, scale):
    label = f'Суставы {count}/12'
    if width >= 166 and review_font(15 * scale).getlength(label) <= (width - 56) * scale:
        return label
    return f'{count}/12'


def draw_empty_caption(draw, ink):
    label = 'Нет подтверждённых поз'
    font = review_font(20)
    right = max(279, 27 + font.getbbox(label)[2] - 1)
    draw.rounded_rectangle((14, 10, right, 47), radius=9, fill=ink)
    draw.text((27, 19), label, font=font, fill='#dfedf6')
