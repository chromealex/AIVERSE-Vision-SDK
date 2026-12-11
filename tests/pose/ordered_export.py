"""Ordered offline video export with bounded buffering."""
from concurrent.futures import ThreadPoolExecutor


def export_frames(stream, write, overlap):
    """Overlap inference with one ordered writer, retaining at most one export."""
    if not overlap:
        for frame in stream:
            write(frame)
        return
    # Captions, layout, log and encoder are stateful. Only this worker uses them.
    # Do not use the inference pool here — tile jobs can wait for one another.
    with ThreadPoolExecutor(max_workers=1) as writer:
        pending = None
        for frame in stream:
            if pending is not None:
                pending.result()
            pending = writer.submit(write, frame)
        if pending is not None:
            pending.result()
