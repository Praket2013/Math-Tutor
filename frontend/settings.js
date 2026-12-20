const appearance = window.MathTutorAppearance;
const textColor = document.getElementById("text-color");
const backgroundColor = document.getElementById("background-color");
const mainFont = document.getElementById("main-font");
const secondaryFont = document.getElementById("secondary-font");
const settingsStatus = document.getElementById("settings-status");

const savedSettings = appearance.load();
textColor.value = savedSettings.textColor;
backgroundColor.value = savedSettings.backgroundColor;
mainFont.value = savedSettings.mainFont;
secondaryFont.value = savedSettings.secondaryFont;

function saveSettings() {
    const settings = {
        textColor: textColor.value,
        backgroundColor: backgroundColor.value,
        mainFont: mainFont.value,
        secondaryFont: secondaryFont.value
    };

    appearance.apply(settings);

    try {
        appearance.save(settings);
        settingsStatus.textContent = "Settings saved.";
    } catch (error) {
        console.error("Could not save appearance settings.", error);
        settingsStatus.textContent = "Changes apply for this page but could not be saved.";
    }
}

textColor.addEventListener("input", saveSettings);
backgroundColor.addEventListener("input", saveSettings);
mainFont.addEventListener("change", saveSettings);
secondaryFont.addEventListener("change", saveSettings);
