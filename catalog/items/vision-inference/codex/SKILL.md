---
name: vision-inference
description: Use when writing, changing or debugging real-time camera or video inference with OpenCV or MediaPipe - capture loops, frame handling, landmarks, latency. Do not use for model training, inference servers or APIs (model-serving), or offline dataset checks.
---
# Real-time vision inference

Scope: {{scope}}. Change vision code only inside this scope.

## 1. Read first

Find the installed OpenCV and MediaPipe versions, the model files, the target device and OS, the
frame source (camera, file, stream), whether there is a display, the latency goal and the training
preprocessing. Keep the existing API and runtime unless asked to migrate.

## 2. Color and preprocessing

- OpenCV decodes to BGR. MediaPipe and most models expect RGB: convert once with
  `cv2.cvtColor`, and draw or save with BGR. A swap raises no error, only worse results.
- Match training exactly: color order, resize method, crop or padding, scaling, mean and std,
  layout and dtype. `cv2.resize` takes `(width, height)`; array shape is `(height, width, channels)`.
- Map boxes and points back through the same crop, padding, scale and flip.

## 3. Capture and failures

- Check `isOpened()` after `VideoCapture`, and `ret` after every `read()`. A failed read is the
  end of a file, or for a camera an error to retry a bounded number of times and then report.
- Make the camera index or URL configurable. Index 0 is not always the wanted camera.
- Requested width, height or FPS may be ignored. Read back with `get` or check the frame shape.
- Call `release()` in `finally`, so errors and Ctrl+C free the camera.
- `imshow` needs a GUI build and a display, and `waitKey` to refresh. On headless servers and
  containers, make the preview optional.
- Install only one of `opencv-python`, `opencv-contrib-python` and their `-headless` variants:
  all provide `cv2`. Check the lock file, since a dependency may pull in another one.

## 4. Latency

- A loop slower than the camera can process old, buffered frames. For live input, read in a
  capture thread that keeps only the newest frame (one slot or a queue of size 1), with a lock,
  a stop flag and a join before `release()`.
- `CAP_PROP_BUFFERSIZE` works only on some backends. Do not rely on it without measuring.
- For files where every frame counts, do not drop frames.
- Time capture, preprocessing, inference, postprocessing and drawing with `time.perf_counter`.
  After warm-up, report p50 and p95 per stage, frame age at output and dropped frames. Do not
  quote a guessed FPS or the camera's nominal FPS as processing speed.

## 5. MediaPipe

- Two APIs exist: legacy `mp.solutions.*` and Tasks (`mp.tasks`, with a model file). Recent
  releases no longer ship `mp.solutions`. Read the installed version before writing calls.
- Tasks running mode must match the call: `IMAGE` with `detect`, `VIDEO` with
  `detect_for_video`, `LIVE_STREAM` with `detect_async` and a result callback. Method names
  differ by task (for example `recognize`, `segment`).
- `VIDEO` and `LIVE_STREAM` need timestamps in milliseconds that always increase. Use a monotonic
  clock or the frame position, and never repeat a value.
- `LIVE_STREAM` returns at once, drops frames while busy and calls back on another thread. Do not
  assume one result per frame; pair results by timestamp.
- Image landmarks `x` and `y` are normalized: multiply by the width and height of the image that
  was passed in. Values can fall outside it, so clip before indexing.
- Handedness depends on mirroring, and the convention differs: the legacy solution assumes a
  mirrored (selfie) image, while the current Tasks reference says mirroring inverts the labels.
  Check the docs for the installed version and test with a known hand.
- Create the detector once, reuse it, and close it (`with` or `close()`).

## 6. Confidence and smoothing

- Handle "nothing detected" before indexing results, and clear stale state.
- Keep thresholds in configuration and choose them on recorded examples.
- Smooth jitter or require several consecutive frames before acting. Both add delay: state it.
  Do not mix the history of different people or hands; list order is not an identity.

## 7. Test without a camera

Put processing in a function that takes a frame and returns results. Test it with saved frames or a
short clip that the project may keep, including no detection, partial views and poor light. Check
results within a tolerance. Test read failure with a fake capture object.

## 8. Privacy and report

Frames can show faces and private places. Do not store, log or upload them unless asked, and keep
debug dumps off by default. Report what changed, what you ran, the measurements with their hardware,
and what was not tested, such as a live camera or the target device.
