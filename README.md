A virtual display for the MicroPython Unix port, designed to render a `framebuf.FrameBuffer.`
It is built on libffi, SDL2, and MicroPython’s `framebuf` module.

Modified from [https://github.com/PyDevices/pydisplay/blob/main/src/lib/displaysys/sdldisplay](https://github.com/PyDevices/pydisplay/blob/main/src/lib/displaysys/sdldisplay)

## Useage:

```
import framebuf
import sdl2_fb

# support all framebuf color formats
fb = sdl2_fb.SDL2_FB(color_format=framebuf.RGB565, scale=2)

# draw something
fb.rect(0, 0, 100, 100, 0xff00, True)

# show
fb.show()
```

For more usage example, see [test.py](test.py).