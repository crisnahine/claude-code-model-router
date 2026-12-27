"""Puts everything together and runs it."""
import asyncio
import json
from pathlib import Path

from quaydesk import board
from quaydesk.engineer import Engineer
from quaydesk.hoists import Hoists
from quaydesk.server import Server


def make(config):
    engineer = Engineer()
    hoists = Hoists([tuple(hoist) for hoist in config["hoists"]], engineer, every=config["inspection_every"], limit=config["inspection_limit"])
    return hoists, Server(hoists, engineer)


async def serve(hoists, server, port):
    listening = await asyncio.start_server(server.connection, port=port)
    try:
        while True:
            print("\033[H\033[J" + "\n".join(board.lines(hoists.status())), flush=True)
            await asyncio.sleep(0.5)
    finally:
        listening.close()
        await hoists.close()


def main(path):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    hoists, server = make(config)
    try:
        asyncio.run(serve(hoists, server, config["port"]))
    except KeyboardInterrupt:
        pass
