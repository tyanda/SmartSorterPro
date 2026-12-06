"""Скрипт для генерации иконки SmartSorterPro"""
from PIL import Image, ImageDraw, ImageFont
import os

def create_icon():
    """Создаёт иконку 256x256 для SmartSorterPro"""
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Фон — закруглённый прямоугольник с градиентом
    # Верхняя половина (тёмно-синий)
    for y in range(size):
        r = int(41 + (52 - 41) * y / size)
        g = int(128 + (152 - 128) * y / size)
        b = int(185 + (219 - 185) * y / size)
        for x in range(size):
            # Проверка на скруглённые углы
            dx = min(x, size - x)
            dy = min(y, size - y)
            if dx * dx + dy * dy > 3600:  # радиус скругления ~60
                continue
            draw.point((x, y), fill=(r, g, b, 255))

    # Рисуем закруглённый прямоугольник через маску
    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle([(8, 8), (size-9, size-9)], radius=40, fill=255)

    # Фон с градиентом
    bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for y in range(size):
        r = int(41 + (52 - 41) * y / size)
        g = int(128 + (152 - 128) * y / size)
        b = int(185 + (219 - 185) * y / size)
        for x in range(size):
            bg.putpixel((x, y), (r, g, b, 255))

    # Применяем маску
    bg.putalpha(mask)
    img = bg

    # Рисуем символ сортировки (стрелки вверх-вниз)
    draw = ImageDraw.Draw(img)

    # Центр иконки
    cx, cy = size // 2, size // 2

    # Параметры стрелок
    arrow_color = (255, 255, 255, 255)
    arrow_width = 8

    # Верхняя стрелка (вверх)
    # Вертикальная линия
    draw.line([(cx, cy - 60), (cx, cy - 10)], fill=arrow_color, width=arrow_width)
    # Левая часть галочки
    draw.line([(cx, cy - 60), (cx - 25, cy - 35)], fill=arrow_color, width=arrow_width)
    # Правая часть галочки
    draw.line([(cx, cy - 60), (cx + 25, cy - 35)], fill=arrow_color, width=arrow_width)

    # Нижняя стрелка (вниз)
    # Вертикальная линия
    draw.line([(cx, cy + 60), (cx, cy + 10)], fill=arrow_color, width=arrow_width)
    # Левая часть галочки
    draw.line([(cx, cy + 60), (cx - 25, cy + 35)], fill=arrow_color, width=arrow_width)
    # Правая часть галочки
    draw.line([(cx, cy + 60), (cx + 25, cy + 35)], fill=arrow_color, width=arrow_width)

    # Горизонтальные линии (файлы)
    line_color = (255, 255, 255, 200)
    for i, y_offset in enumerate([-30, -15, 15, 30]):
        draw.line([(cx - 40, cy + y_offset), (cx + 40, cy + y_offset)],
                  fill=line_color, width=4)

    # Сохраняем как PNG (для временного использования)
    png_path = os.path.join(os.path.dirname(__file__), "icon_temp.png")
    img.save(png_path, "PNG")
    print(f"PNG иконка сохранена: {png_path}")

    # Сохраняем как ICO (многократные размеры)
    ico_path = os.path.join(os.path.dirname(__file__), "icon.ico")

    # Создаём версии разных размеров для ICO
    sizes = [256, 128, 64, 48, 32, 16]
    icon_images = []
    for s in sizes:
        resized = img.resize((s, s), Image.LANCZOS)
        icon_images.append(resized)

    # Сохраняем ICO
    icon_images[0].save(
        ico_path,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=icon_images[1:]
    )
    print(f"ICO иконка сохранена: {ico_path}")

    # Удаляем временный PNG
    if os.path.exists(png_path):
        os.remove(png_path)

    return ico_path

if __name__ == "__main__":
    path = create_icon()
    print(f"\nИконка создана: {path}")
    print(f"Размер: {os.path.getsize(path)} байт")
