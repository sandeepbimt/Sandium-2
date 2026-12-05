# Reading the Sandium build log

| Banner | Meaning |
| --- | --- |
| **BUILD SUCCEEDED** (green) | The signed APK passed verification and is ready for CircleCI to upload. Open **Artifacts** for the download. This does not mean the upload, checkpoint archive, or phone tests have finished. |
| **BUILD FAILED** (red) | A recorded build step returned a real error. The banner names the step and exit code. Look above it for the first error. |
| **SAVING CHECKPOINT / CHECKPOINT SAVED** (yellow) | Read the line below the banner. It says whether a later job will resume the build, whether the build is saving its handoff before upload, or whether it is archiving the already-built result. Saving a partial checkpoint is not APK success. |
| **CHECKPOINT ARCHIVE FAILED** (red) | The post-upload archive failed. This does not invalidate an already verified and uploaded APK. |
| **BUILD LOGGING FAILED** (red) | The runner could not launch or capture the command; inspect the reported error. |

A `RAWS_PHASE_HEARTBEAT` is a 30-second status message, not an extra task. If the preceding banner says **SAVING CHECKPOINT**, the build is packaging files for the next job or a future run. CircleCI's job status is authoritative if a job is cancelled or killed externally before a final banner can print. The same uppercase headings are readable in downloaded plain-text logs.

The banners do not change time limits, checkpoint contents, signing, or failure handling.
