const appearance = window.MathTutorAppearance;
const textColor = document.getElementById("text-color");
const backgroundColor = document.getElementById("background-color");
const mainFont = document.getElementById("main-font");
const secondaryFont = document.getElementById("secondary-font");
const resetSettings = document.getElementById("resetSettings");
const settingsStatus = document.getElementById("settings-status");

const savedSettings = appearance.load();
textColor.value = savedSettings.textColor;
backgroundColor.value = savedSettings.backgroundColor;
mainFont.value = savedSettings.mainFont;
secondaryFont.value = savedSettings.secondaryFont;

function saveSettings(successMessage = "Settings saved.") {
    const settings = {
        textColor: textColor.value,
        backgroundColor: backgroundColor.value,
        mainFont: mainFont.value,
        secondaryFont: secondaryFont.value
    };

    appearance.apply(settings);

    try {
        appearance.save(settings);
        settingsStatus.textContent = successMessage;
    } catch (error) {
        console.error("Could not save appearance settings.", error);
        settingsStatus.textContent = "Changes apply for this page but could not be saved.";
    }
}

textColor.addEventListener("input", () => saveSettings());
backgroundColor.addEventListener("input", () => saveSettings());
mainFont.addEventListener("change", () => saveSettings());
secondaryFont.addEventListener("change", () => saveSettings());
resetSettings.addEventListener("click", () => {
    const defaults = appearance.defaults();
    textColor.value = defaults.textColor;
    backgroundColor.value = defaults.backgroundColor;
    mainFont.value = defaults.mainFont;
    secondaryFont.value = defaults.secondaryFont;
    saveSettings("Settings reset to defaults.");
});
