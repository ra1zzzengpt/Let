package dev.homelet.licenseheader

/**
 * A named license header template. Built-in presets are constants; user presets are
 * stored by [LicensePresetService].
 */
data class LicensePreset(
    val id: String,
    val name: String,
    val text: String,
    val builtIn: Boolean,
) {
    override fun toString(): String = if (builtIn) name else "$name (custom)"
}
