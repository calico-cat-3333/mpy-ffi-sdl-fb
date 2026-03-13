# SPDX-FileCopyrightText: 2024 Brad Barnett
#
# SPDX-License-Identifier: MIT

import framebuf
from sdl2_lib import (
    SDL_Init,
    SDL_Quit,
    SDL_GetError,
    SDL_CreateWindow,
    SDL_CreateRenderer,
    SDL_DestroyWindow,
    SDL_DestroyRenderer,
    SDL_DestroyTexture,
    SDL_SetRenderDrawColor,
    SDL_RenderPresent,
    SDL_RenderSetLogicalSize,
    SDL_SetWindowSize,
    SDL_RenderCopyEx,
    SDL_SetRenderTarget,
    SDL_SetTextureBlendMode,
    SDL_RenderFillRect,
    SDL_RenderCopy,
    SDL_UpdateTexture,
    SDL_CreateTexture,
    SDL_PIXELFORMAT_RGB565,
    SDL_TEXTUREACCESS_TARGET,
    SDL_BLENDMODE_NONE,
    SDL_RENDERER_ACCELERATED,
    SDL_RENDERER_PRESENTVSYNC,
    SDL_WINDOWPOS_CENTERED,
    SDL_WINDOW_SHOWN,
    SDL_INIT_EVERYTHING,
    SDL_Rect,
    SDL_PollEvent,
    SDL_GetKeyName,
    SDL_Event,
    SDL_QUIT,
    SDL_BUTTON_LMASK,
    SDL_BUTTON_MMASK,
    SDL_BUTTON_RMASK,
    SDL_MOUSEBUTTONDOWN,
    SDL_MOUSEBUTTONUP,
    SDL_MOUSEMOTION,
    SDL_MOUSEWHEEL,
    SDL_KEYDOWN,
    SDL_KEYUP,
)

try:
    from typing import Optional, Union, Sequence
except ImportError:
    pass

from time import ticks_ms, ticks_add


def color_rgb(color):
    """
    color can be an 16-bit integer or a tuple, list or bytearray of length 2 or 3.
    """
    if isinstance(color, int):
        # convert 16-bit int color to 2 bytes
        color = (color & 0xFF, color >> 8)
    if len(color) == 2:
        r = color[1] & 0xF8 | (color[1] >> 5) & 0x7  # 5 bit to 8 bit red
        g = color[1] << 5 & 0xE0 | (color[0] >> 3) & 0x1F  # 6 bit to 8 bit green
        b = color[0] << 3 & 0xF8 | (color[0] >> 2) & 0x7  # 5 bit to 8 bit blue
    else:
        r, g, b = color
    return (r, g, b)

def color565(r, g=None, b=None):
    """
    Convert RGB values to a 16-bit color value.

    Args:
        r (int, tuple or list): The red value or a tuple or list of RGB values.
        g (int): The green value.
        b (int): The blue value.

    Returns:
        (int): The 16-bit color value
    """
    if isinstance(r, (tuple, list)):
        r, g, b = r[:3]
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)

def gs4_as_rgb111(i):
    return color565(((i >> 2) & 1) * 255, ((i >> 1) & 1) * 255, (i & 1) * 255)


def retcheck(retvalue):
    # Check the return value of an SDL function and raise an exception if it's not 0
    if retvalue:
        raise RuntimeError(SDL_GetError())


class SDL2_FB(framebuf.FrameBuffer):
    """
    A class to emulate an LCD using SDL2.
    Provides scrolling and rotation functions similar to an LCD.  The .texture
    object functions as the LCD's internal memory.

    Args:
        width (int, optional): The width of the display. Defaults to 320.
        height (int, optional): The height of the display. Defaults to 240.
        color_format (int, optional): The color format of the framebuffer. Defaults to framebuf.RGB565.
        title (str, optional): The title of the display window. Defaults to "SDL2 Display".
        scale (float, optional): The scale of the display. Defaults to 1.0.
        window_flags (int, optional): The flags for creating the display window. Defaults to SDL_WINDOW_SHOWN.
        render_flags (int, optional): The flags for creating the renderer. Defaults to SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC.
        x (int, optional): The x-coordinate of the display window's position. Defaults to SDL_WINDOWPOS_CENTERED.
        y (int, optional): The y-coordinate of the display window's position. Defaults to SDL_WINDOWPOS_CENTERED.
    """

    def __init__(
        self,
        width=320,
        height=240,
        color_format=framebuf.RGB565,
        title="SDL2 Display",
        scale=1.0,
        window_flags=SDL_WINDOW_SHOWN,
        render_flags=SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC,
        x=SDL_WINDOWPOS_CENTERED,
        y=SDL_WINDOWPOS_CENTERED,
        gen_pattle=None
    ):
        self.width = width
        self.height = height
        self.color_format = color_format
        self._title = title
        self._window_flags = window_flags
        self._scale = scale
        self._buffer = None
        self._requires_byteswap = False

        self.color_depth = 16
        self._px_format = SDL_PIXELFORMAT_RGB565
        if self.color_format in (framebuf.MONO_VLSB, framebuf.MONO_HLSB, framebuf.MONO_HMSB):
            self._bbp = 1
        elif self.color_format == framebuf.GS2_HMSB:
            self._bbp = 2
        elif self.color_format == framebuf.GS4_HMSB:
            self._bbp = 4
        elif self.color_format == framebuf.GS8:
            self._bbp = 8
        else:
            self._bbp = 16

        retcheck(SDL_Init(SDL_INIT_EVERYTHING))
        self._window = SDL_CreateWindow(
            self._title.encode(),
            x,
            y,
            int(self.width * self._scale),
            int(self.height * self._scale),
            self._window_flags,
        )
        if not self._window:
            raise RuntimeError(f"{SDL_GetError()}")
        self._renderer = SDL_CreateRenderer(self._window, -1, render_flags)
        if not self._renderer:
            raise RuntimeError(f"{SDL_GetError()}")

        self._buffer = SDL_CreateTexture(
            self._renderer,
            self._px_format,
            SDL_TEXTUREACCESS_TARGET,
            self.width,
            self.height,
        )
        if not self._buffer:
            raise RuntimeError(f"{SDL_GetError()}")
        retcheck(SDL_SetTextureBlendMode(self._buffer, SDL_BLENDMODE_NONE))

        self.fbuf = bytearray(self.width * self.height * self._bbp // 8)
        super().__init__(self.fbuf, self.width, self.height, self.color_format)
        if self.color_format != framebuf.RGB565:
            palette_len = (2 ** self._bbp)
            palette_div = palette_len - 1
            self.real_buf = bytearray(self.width * self.height * 2)
            self.real_buf_fb = framebuf.FrameBuffer(self.real_buf, self.width, self.height, framebuf.RGB565)
            self.palette_buf = bytearray(palette_len * 2)
            self.palette_fb = framebuf.FrameBuffer(self.palette_buf, palette_len, 1, framebuf.RGB565)
            for i in range(palette_len):
                if gen_pattle == None:
                    self.palette_fb.pixel(i, 0, color565(255 * i // palette_div, 255 * i // palette_div, 255 * i // palette_div))
                else:
                    self.palette_fb.pixel(i, 0, gen_pattle(i))
        else:
            self.real_buf = self.fbuf
        self.init()

    ############### Required API Methods ################

    def init(self) -> None:
        """
        Initializes the display instance.  Called by __init__
        """
        retcheck(
            SDL_SetWindowSize(
                self._window,
                int(self.width * self._scale),
                int(self.height * self._scale),
            )
        )
        retcheck(SDL_RenderSetLogicalSize(self._renderer, self.width, self.height))

    def _blit_rect(self, buffer: memoryview, x: int, y: int, w: int, h: int):
        """
        Blits a buffer to the display.

        Args:
            buffer (memoryview): The buffer to blit.
            x (int): The x-coordinate of the buffer.
            y (int): The y-coordinate of the buffer.
            w (int): The width to blit.
            h (int): The height to blit.

        Returns:
            (tuple): A tuple containing the x, y, w, h values.
        """
        pitch = int(w * self.color_depth // 8)
        if len(buffer) != pitch * h:
            raise ValueError("Buffer size does not match dimensions")
        blitRect = SDL_Rect(x, y, w, h)
        retcheck(SDL_UpdateTexture(self._buffer, blitRect, buffer, pitch))
        self.render(blitRect)
        return (x, y, w, h)

    ############### Class Specific Methods ##############

    def render(self, renderRect: Optional[SDL_Rect] = None):
        """
        Render the display.  Automatically called after blitting or filling the display.

        Args:
            renderRect (Optional[SDL_Rect], optional): The rectangle to render. Defaults to None.
        """
        retcheck(SDL_RenderCopy(self._renderer, self._buffer, renderRect, renderRect))


    def show(self) -> None:
        """
        Show the display.
        """
        if self.color_format != framebuf.RGB565:
            self.real_buf_fb.blit((self.fbuf, self.width, self.height, self.color_format), 0, 0, -1, self.palette_fb)
        self._blit_rect(self.real_buf, 0, 0, self.width, self.height)
        SDL_RenderPresent(self._renderer)

    def deinit(self) -> None:
        """
        Deinitializes the sdl2lcd instance.
        """
        retcheck(SDL_DestroyTexture(self._buffer))
        retcheck(SDL_DestroyRenderer(self._renderer))
        retcheck(SDL_DestroyWindow(self._window))
        retcheck(SDL_Quit())