package dev.homelet.licenseheader

import com.intellij.openapi.components.PersistentStateComponent
import com.intellij.openapi.components.State
import com.intellij.openapi.components.Storage
import com.intellij.openapi.components.service
import java.util.UUID

/**
 * Stores user-defined presets and the last selected preset in the IDE configuration
 * directory (`options/licenseHeader.xml`).
 */
@State(name = "LicenseHeader", storages = [Storage("licenseHeader.xml")])
class LicensePresetService : PersistentStateComponent<LicensePresetService.State> {

    class State {
        var customPresets: MutableList<StoredPreset> = mutableListOf()
        var lastPresetId: String? = null
        var lastProjectExtensions: String = DEFAULT_PROJECT_EXTENSIONS
    }

    class StoredPreset {
        var id: String = ""
        var name: String = ""
        var text: String = ""

        constructor()

        constructor(id: String, name: String, text: String) {
            this.id = id
            this.name = name
            this.text = text
        }
    }

    private var state = State()

    override fun getState(): State = state

    override fun loadState(state: State) {
        this.state = state
    }

    fun allPresets(): List<LicensePreset> = BuiltInPresets.all + customPresets()

    fun customPresets(): List<LicensePreset> = state.customPresets.mapNotNull { stored ->
        if (stored.name.isBlank()) {
            null
        } else {
            LicensePreset(
                id = stored.id.ifBlank { "custom-${stored.name.hashCode()}" },
                name = stored.name,
                text = stored.text,
                builtIn = false,
            )
        }
    }

    fun findPreset(id: String?): LicensePreset? = id?.let { wanted ->
        allPresets().firstOrNull { it.id == wanted }
    }

    fun saveCustom(name: String, text: String): LicensePreset {
        val preset = StoredPreset(
            id = "custom-${UUID.randomUUID()}",
            name = name.trim(),
            text = text.trim(),
        )
        state.customPresets.add(preset)
        return LicensePreset(preset.id, preset.name, preset.text, builtIn = false)
    }

    fun updateCustom(id: String, text: String): LicensePreset? {
        val stored = state.customPresets.firstOrNull { it.id == id } ?: return null
        stored.text = text.trim()
        return LicensePreset(stored.id, stored.name, stored.text, builtIn = false)
    }

    fun deleteCustom(id: String): Boolean {
        val removed = state.customPresets.removeIf { it.id == id }
        if (removed && state.lastPresetId == id) {
            state.lastPresetId = null
        }
        return removed
    }

    fun lastPresetId(): String? = state.lastPresetId

    fun rememberPreset(id: String) {
        state.lastPresetId = id
    }

    fun lastProjectExtensions(): String = state.lastProjectExtensions.ifBlank { DEFAULT_PROJECT_EXTENSIONS }

    fun rememberProjectExtensions(value: String) {
        state.lastProjectExtensions = value
    }

    companion object {
        const val DEFAULT_PROJECT_EXTENSIONS = "kt, kts, java, c, h, cpp, hpp, cc, cxx, rs, go, py, js, ts, tsx, jsx, sh, xml, html, css, yaml, yml, toml"

        fun getInstance(): LicensePresetService = service<LicensePresetService>()
    }
}
