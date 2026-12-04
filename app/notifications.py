import asyncio
import logging

logger = logging.getLogger("uvicorn.error")  # prints in the terminal that runs uvicorn


async def send_welcome_email(email: str) -> None:
    """Stand-in for a slow mail server: wait 2 seconds, then log that it was sent."""
    await asyncio.sleep(2)
    logger.info("Welcome email sent to %s", email)
