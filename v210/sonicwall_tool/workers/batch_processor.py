import os
from concurrent.futures import ProcessPoolExecutor, as_completed


def run_parallel_batch(
    file_paths,
    output_folder,
    processor_fn,
    stop_event,
    on_file_started,
    on_file_finished,
):
    """
    Execute processor_fn(input_path, output_folder) across files.

    Uses ProcessPoolExecutor when multiple files are queued so heavy Excel/CSV
    parsing and validation run in parallel across CPU cores, while streaming
    progress callbacks back to the coordinator thread.
    """
    processed_files = 0
    failed_files = 0
    processed_paths = []
    total_files = len(file_paths)

    if total_files == 0:
        return processed_files, failed_files, processed_paths

    # Single-file optimization: avoid spawning child process overhead for 1 file
    if total_files == 1:
        input_path = file_paths[0]
        if stop_event.is_set():
            return processed_files, failed_files, processed_paths

        on_file_started(input_path)
        result = processor_fn(input_path, output_folder)
        if result.get("success"):
            processed_files += 1
            processed_paths.append(input_path)
        else:
            failed_files += 1

        on_file_finished(
            input_path=input_path,
            logs=result.get("logs", []),
            processed_count=processed_files,
            total_count=total_files,
        )
        return processed_files, failed_files, processed_paths

    # Multi-file parallel processing across CPU cores
    max_workers = min(total_files, os.cpu_count() or 1)
    executor = ProcessPoolExecutor(max_workers=max_workers)
    future_to_path = {}

    try:
        for input_path in file_paths:
            if stop_event.is_set():
                break
            future = executor.submit(processor_fn, input_path, output_folder)
            future_to_path[future] = input_path

        for future in as_completed(future_to_path):
            input_path = future_to_path[future]

            if stop_event.is_set():
                # Cancel remaining pending tasks immediately
                for pending in future_to_path:
                    if not pending.done():
                        pending.cancel()
                break

            on_file_started(input_path)

            try:
                result = future.result()
            except Exception as exc:
                result = {
                    "success": False,
                    "input_path": input_path,
                    "logs": [f"[ERROR] {os.path.basename(input_path)}: {exc}"],
                }

            if result.get("success"):
                processed_files += 1
                processed_paths.append(input_path)
            else:
                failed_files += 1

            on_file_finished(
                input_path=input_path,
                logs=result.get("logs", []),
                processed_count=processed_files,
                total_count=total_files,
            )
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    return processed_files, failed_files, processed_paths