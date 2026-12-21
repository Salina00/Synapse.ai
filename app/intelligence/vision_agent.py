import time

class MockVisionAgent:
    def analyze(self, image, instruction):
        start_time = time.perf_counter()
        print("Mock AI is analyzing the request....")
        time.sleep(2) # This pauses the current thread for approximately 2 seconds.

        response = {
            "instruction": instruction,
            "image_recieved": image is not None,
            "decision": "Mock analysis completed successfully"
        }
        inference_time = time.perf_counter() - start_time

        return {
            "response": response,
            "inference_time": inference_time
        }