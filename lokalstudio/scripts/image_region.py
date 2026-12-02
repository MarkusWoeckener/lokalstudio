"""Pixel rectangles for Pillow crops. Right and bottom edges are exclusive."""


def pixel_edges(size, edges, *, minimum=1):
    width, height = size
    left, top, right, bottom = edges
    if not (0 <= left < right <= width and 0 <= top < bottom <= height
            and right - left >= minimum and bottom - top >= minimum):
        raise ValueError(f"Region must fit within {width} × {height} and cover at least {minimum} × {minimum} pixels.")
    return left, top, right, bottom


def pixel_extent(size, xywh, *, minimum=1):
    x, y, width, height = xywh
    return pixel_edges(size, (x, y, x + width, y + height), minimum=minimum)


def fractional_extent(size, xywh):
    x, y, w, h = xywh
    if not (0 <= x and 0 <= y and w > 0 and h > 0 and x + w <= 1.000001 and y + h <= 1.000001):
        raise ValueError("Specify the ROI as normalized x,y,width,height.")
    width, height = size
    return pixel_edges(size, (round(x * width), round(y * height),
                              round((x + w) * width), round((y + h) * height)))
