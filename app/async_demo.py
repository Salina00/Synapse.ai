import asyncio

async def scree_observer(): # defines a coroutine that simulates screen observation
    for i in range(3):
        print(f"Screen captured: {i+1}")
        await asyncio.sleep(1) # waits for one second without blocking the event loop

async def voice_listner():
    for i in range(3):
        print(f"Listning for voice: {i+1}")
        await asyncio.sleep(2)

async def main():
    await asyncio.gather( # schedules both coroutines to make progress concurrently
        scree_observer(),
        voice_listner()
    )

if __name__ == "__main__":
    asyncio.run(main())