"""Laptop actions through pyautogui. Moving the mouse to a screen corner aborts (pyautogui fail-safe)."""

import sys


def map_action(action):
    """Keep tab shortcuts; close a macOS window with Command+W."""
    return "command+w" if sys.platform == "darwin" and action == "alt+f4" else action


def run_laptop_action(action):
    import pyautogui
    pyautogui.FAILSAFE = True
    action = map_action(action)
    if action == "scroll_down":
        pyautogui.scroll(-400)
    elif action == "scroll_up":
        pyautogui.scroll(400)
    else:  # key combination like "ctrl+tab" or "alt+f4"
        pyautogui.hotkey(*action.split("+"))
