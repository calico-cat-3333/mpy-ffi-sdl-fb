import sdl2_fb
import framebuf
from random import randint

cf = framebuf.GS4_HMSB

if cf in (framebuf.MONO_VLSB, framebuf.MONO_HLSB, framebuf.MONO_HMSB):
    colors = [0, 1]
    sc = 120
elif cf == framebuf.GS2_HMSB:
    colors = [0, 1, 2, 3]
    sc = 60
elif cf == framebuf.GS4_HMSB:
    colors = [i for i in range(2 ** 4)]
    sc = 15
elif cf == framebuf.GS8:
    colors = [i for i in range(2 ** 8)]
    sc = 1
elif cf == framebuf.RGB565:
    colors = [sdl2_fb.color565(randint(0, 255), randint(0, 255), randint(0, 255)) for i in range(16)]
    print([hex(i) for i in colors])
    sc = 15

fb = sdl2_fb.SDL2_FB(400, 300, color_format=cf, scale=2, gen_pattle=sdl2_fb.gs4_as_rgb111)

for i, k in enumerate(colors):
    fb.rect(0, 0, (len(colors) - i) * sc, (len(colors) - i) * sc, k, True)

fb.show()

a=input()