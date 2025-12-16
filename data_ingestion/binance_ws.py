# import asyncio
# import json
# import websockets
# from datetime import datetime

# from storage.database import SessionLocal, Tick

# # Binance Futures combined trade stream (BTC + ETH)
# BINANCE_WS_URL = (
#     "wss://fstream.binance.com/stream?streams="
#     "btcusdt@trade/ethusdt@trade"
# )

# async def stream_trades():
#     while True:  # auto-reconnect loop
#         try:
#             async with websockets.connect(
#                 BINANCE_WS_URL,
#                 ping_interval=20,
#                 ping_timeout=20
#             ) as websocket:

#                 print(" Connected to Binance WebSocket")

#                 async for message in websocket:
#                     payload = json.loads(message)

#                     # Combined stream format safety
#                     if "data" not in payload:
#                         continue

#                     data = payload["data"]

#                     # Ensure trade message
#                     if "p" not in data or "T" not in data or "s" not in data:
#                         continue

#                     price = float(data["p"])
#                     timestamp = datetime.fromtimestamp(data["T"] / 1000)
#                     symbol = data["s"]

#                     session = SessionLocal()
#                     session.add(
#                         Tick(
#                             symbol=symbol,
#                             price=price,
#                             timestamp=timestamp
#                         )
#                     )
#                     session.commit()
#                     session.close()

#         except websockets.exceptions.ConnectionClosedError as e:
#             print(f"WebSocket disconnected: {e}. Reconnecting in 5 seconds...")
#             await asyncio.sleep(5)

#         except Exception as e:
#             print(f"Unexpected error: {e}. Reconnecting in 5 seconds...")
#             await asyncio.sleep(5)


# if __name__ == "__main__":
#     asyncio.run(stream_trades())


import asyncio
import json
import websockets
from datetime import datetime

from storage.database import SessionLocal, Tick

BINANCE_WS_URL = (
    "wss://fstream.binance.com/stream?streams="
    "btcusdt@trade/ethusdt@trade"
)

async def stream_trades():
    while True:
        try:
            async with websockets.connect(
                BINANCE_WS_URL,
                ping_interval=20,
                ping_timeout=20,
                max_queue=1000
            ) as websocket:

                print("Connected to Binance WebSocket")

                session = SessionLocal()
                buffer = []
                BATCH_SIZE = 100

                async for message in websocket:
                    payload = json.loads(message)

                    if "data" not in payload:
                        continue

                    data = payload["data"]
                    required = {"p", "q", "T", "s"}
                    if not required.issubset(data):
                        continue

                    price = float(data["p"])
                    qty = float(data["q"])
                    timestamp = datetime.fromtimestamp(data["T"] / 1000)
                    symbol = data["s"]

                    buffer.append(
                        Tick(
                            symbol=symbol,
                            price=price,
                            qty=qty,
                            timestamp=timestamp
                        )
                    )

                    if len(buffer) >= BATCH_SIZE:
                        session.bulk_save_objects(buffer)
                        session.commit()
                        buffer.clear()

        except websockets.exceptions.ConnectionClosedError as e:
            print(f"WebSocket disconnected: {e}. Reconnecting in 5 seconds...")
            try:
                session.close()
            except:
                pass
            await asyncio.sleep(5)

        except Exception as e:
            print(f" Unexpected error: {e}. Reconnecting in 5 seconds...")
            try:
                session.close()
            except:
                pass
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(stream_trades())
