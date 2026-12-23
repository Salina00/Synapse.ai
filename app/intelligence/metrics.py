from typing import Any, Dict, List, Optional


class MetricsCalculator:
    def __init__(self, measurements: List[Dict[str, float]]) -> None:
        self.measurements = measurements

    def average(self, metric: str) -> float:

        values = [
            item[metric]
            for item in self.measurements
            if metric in item
        ]

        if not values:
            return 0.0

        return sum(values) / len(values)

    def percentile(self, metric: str, percentile: float) -> float:

        values = sorted(
            item[metric]
            for item in self.measurements
            if metric in item
        )
        if not values:
            return 0.0

        index = round(
            (percentile / 100.0) * (len(values) - 1)
        )
        index = max(0, min(len(values) - 1, index))

        return values[index]

    def throughput(self, total_time: float, frames_processed: Optional[int] = None) -> float:
        if total_time <= 0:
            return 0.0
        count = len(self.measurements) if frames_processed is None else frames_processed
        return count / total_time

    def generate_report(self, total_time: Optional[float] = None) -> Dict[str, Any]:
        report: Dict[str, Any] = {
            "average_inference": self.average("inference_time"),
            "average_queue_delay": self.average("queue_delay"),
            "average_frame_age": self.average("frame_age"),
            "p95_inference": self.percentile("inference_time", 95),
        }
        if total_time is not None:
            report["throughput_fps"] = self.throughput(total_time)
            report["total_time"] = total_time
            report["sample_count"] = len(self.measurements)
        return report
