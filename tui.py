"""TUI (Terminal User Interface) for interactive Claude Agent chat."""

import asyncio
import logging
import sys
import termios

from config import load_config
from claude_agent import stream_claude_response

logger = logging.getLogger(__name__)

# ANSI color codes
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"


def _disable_input() -> list:
    """Disable terminal echo so keystrokes are invisible during streaming.

    Returns the original terminal settings for later restoration.
    """
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    new_settings = termios.tcgetattr(fd)
    # Turn off ECHO (don't show typed characters) and ICANON (don't buffer lines)
    new_settings[3] &= ~(termios.ECHO | termios.ICANON)
    termios.tcsetattr(fd, termios.TCSANOW, new_settings)
    return old_settings


def _restore_input(old_settings: list) -> None:
    """Restore terminal settings and discard any characters typed during streaming."""
    fd = sys.stdin.fileno()
    # Flush queued input so stray keystrokes don't leak into the next prompt
    termios.tcflush(fd, termios.TCIFLUSH)
    termios.tcsetattr(fd, termios.TCSANOW, old_settings)


def _print_banner():
    print(f"""
{CYAN}{BOLD}╔══════════════════════════════════════════╗
║          DingAssistant TUI               ║
║       Claude Agent Interactive Chat      ║
╚══════════════════════════════════════════╝{RESET}
""")


def _print_config_info(config):
    model = config.model or "default"
    mcp_count = len(config.mcp_servers)
    skill_count = len(config.skills)
    print(f"{DIM}Model: {model} | MCP servers: {mcp_count} | Skills: {skill_count}{RESET}")
    print(f"{DIM}Type your message and press Enter. Use 'exit' or Ctrl+C to quit.{RESET}")
    print()


async def _spinner(label: str, stop_event: asyncio.Event) -> None:
    """Show a spinning animation until *stop_event* is set."""
    frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
    idx = 0
    while not stop_event.is_set():
        # \r moves to line start; \033[K clears the rest of the line
        sys.stdout.write(f"\r{DIM}{frames[idx]} {label}{RESET}\033[K")
        sys.stdout.flush()
        idx = (idx + 1) % len(frames)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=0.1)
        except asyncio.TimeoutError:
            pass
    # Erase the spinner line so streaming output starts cleanly
    sys.stdout.write(f"\r\033[K")
    sys.stdout.flush()


async def _handle_input(prompt: str, config) -> None:
    """Stream Claude response for a single user prompt.

    Terminal input is suppressed for the entire duration so that user
    keystrokes neither appear on screen nor pollute the next prompt.
    A spinner is shown while waiting for the first response chunk.
    """
    old_settings = _disable_input()

    # Start spinner while waiting for the first chunk
    stop_spinner = asyncio.Event()
    spinner_task = asyncio.create_task(_spinner("Thinking...", stop_spinner))
    first_chunk = True

    accumulated = ""
    try:
        async for chunk in stream_claude_response(
            prompt=prompt,
            system_prompt=config.system_prompt,
            mcp_servers=config.mcp_servers,
            model=config.model,
        ):
            if first_chunk:
                # Stop spinner and print the Assistant header
                stop_spinner.set()
                await spinner_task
                sys.stdout.write(f"{GREEN}{BOLD}Assistant:{RESET} ")
                sys.stdout.flush()
                first_chunk = False
            sys.stdout.write(chunk)
            sys.stdout.flush()
            accumulated += chunk
    except Exception:
        logger.exception("Error getting response")
        if first_chunk:
            stop_spinner.set()
            await spinner_task
        print(f"\n{YELLOW}[Error: Failed to get response from Claude]{RESET}")
    finally:
        # Ensure spinner is stopped even on unexpected errors
        if not stop_spinner.is_set():
            stop_spinner.set()
            await spinner_task
        _restore_input(old_settings)

    if accumulated and not accumulated.endswith("\n"):
        print()
    print()


async def _run_loop(config) -> None:
    """Main input loop."""
    while True:
        try:
            user_input = await asyncio.to_thread(
                input, f"{CYAN}{BOLD}You:{RESET} "
            )
        except (EOFError, KeyboardInterrupt):
            print(f"\n{DIM}Goodbye!{RESET}")
            break

        user_input = user_input.strip()
        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit", "/exit", "/quit"):
            print(f"{DIM}Goodbye!{RESET}")
            break

        await _handle_input(user_input, config)


def main():
    """Entry point for TUI mode."""
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    config = load_config()

    _print_banner()
    _print_config_info(config)

    try:
        asyncio.run(_run_loop(config))
    except KeyboardInterrupt:
        print(f"\n{DIM}Goodbye!{RESET}")


if __name__ == "__main__":
    main()
