package io.terraxaleid.android

import androidx.core.content.FileProvider

/**
 * Hands the freshly revealed `.map` to the system share sheet.
 *
 * Android 7+ throws on `file://` Uris, so the file is copied into the app cache and served as
 * `content://<applicationId>.fileprovider/exports/<name>`; the authority and paths live in
 * `AndroidManifest.xml` and `res/xml/file_paths.xml`.
 */
class TerraXaleidFileProvider : FileProvider(R.xml.file_paths)
