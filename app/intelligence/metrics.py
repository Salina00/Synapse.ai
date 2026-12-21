class MetricsCalculator:
    def __init__(self, measurements):
        self.measurements = measurements

    def average(self, metric):

        values = [
            item[metric]
            for item in self.measurements
        ]

        if not values:
            return 0

        return sum(values) / len(values)

    def percentile(self, metric, percentile):

        values = sorted(
            item[metric]
            for item in self.measurements
        )
        if not values:
            return 0

        index = round(
            (percentile/100) * (len(values) - 1)
        )

        return values[index]

    def generate_report(self):
        return {
            "average_inference": self.average("inference_time"),
            "average_queue_delay": self.average("queue_delay"),
            "average_frame_age": self.average("frame_age"),
            "p95_inference": self.percentile("inference_time", 95)
        }