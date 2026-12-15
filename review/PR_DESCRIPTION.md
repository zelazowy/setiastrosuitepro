# Image windows: title bar buttons on the left on macOS

On macOS every SASpro window has its close, minimize and zoom buttons on the
left, as the system draws them. Open image windows are the exception:
they are MDI subwindows drawn by Fusion, which always puts the buttons on
the right, Windows-style.

## Change

`_SinglePassTitleStyle.subControlRect` (theme_mixin.py), macOS only:

- The title bar buttons move to the left, in the macOS order: close,
  minimize, zoom. A minimized window shows close, restore and zoom.
- The title stays centered in the space left over and clears the buttons.
- The window icon moves to the right edge. Clicking it still opens the
  system menu, and right-clicking the title bar does the same.

Drawing, hover, clicks and dragging all go through the same rectangles, so
nothing else needed to change. Windows and Linux are unchanged, as is the
"system" theme, which does not use this style.

## Testing

- On macOS (native cocoa and offscreen, at 1× and 2× scale): each button
  closes, minimizes or maximizes its window. Dragging the title moves the
  window, and double-clicking the title maximizes it.
- The non-macOS layout was checked to be identical to plain Fusion.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
