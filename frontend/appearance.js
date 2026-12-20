(() => {
    const STORAGE_KEY = "mathTutorAppearance";
    const DEFAULTS = {
        textColor: "#eef2ff",
        backgroundColor: "#090d17",
        mainFont: "plus-jakarta-sans",
        secondaryFont: "open-dyslexic"
    };
    const FONT_FAMILIES = {
        "plus-jakarta-sans": "Plus Jakarta Sans",
        "open-dyslexic": "OpenDyslexic",
        "open-dyslexic-alta": "OpenDyslexic Alta",
        "open-dyslexic-mono": "OpenDyslexic Mono",
        calibri: "Calibri",
        helvetica: "Helvetica",
        "helvetica-compressed": "Helvetica Compressed",
        "helvetica-rounded": "Helvetica Rounded",
        arial: "Arial",
        "times-new-roman": "Times New Roman"
    };

    function normalize(settings) {
        const values = settings && typeof settings === "object" ? settings : {};
        const isHexColor = value =>
            typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value);

        return {
            textColor: isHexColor(values.textColor) ? values.textColor : DEFAULTS.textColor,
            backgroundColor: isHexColor(values.backgroundColor)
                ? values.backgroundColor
                : DEFAULTS.backgroundColor,
            mainFont: Object.prototype.hasOwnProperty.call(FONT_FAMILIES, values.mainFont)
                ? values.mainFont
                : DEFAULTS.mainFont,
            secondaryFont: Object.prototype.hasOwnProperty.call(FONT_FAMILIES, values.secondaryFont)
                ? values.secondaryFont
                : DEFAULTS.secondaryFont
        };
    }

    function load() {
        try {
            const stored = localStorage.getItem(STORAGE_KEY);
            return normalize(stored ? JSON.parse(stored) : DEFAULTS);
        } catch (error) {
            console.error("Could not load saved appearance settings.", error);
            return { ...DEFAULTS };
        }
    }

    function apply(settings) {
        const values = normalize(settings);
        const root = document.documentElement;
        const mainFont = FONT_FAMILIES[values.mainFont];
        const secondaryFont = FONT_FAMILIES[values.secondaryFont];

        root.style.setProperty("--text", values.textColor);
        root.style.setProperty("--background", values.backgroundColor);
        // CSS tries the secondary family only when the main family cannot provide a glyph.
        root.style.setProperty(
            "--font-stack",
            `"${mainFont}", "${secondaryFont}", Arial, sans-serif`
        );
    }

    function save(settings) {
        const values = normalize(settings);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(values));
        return values;
    }

    window.MathTutorAppearance = {
        load,
        defaults: () => ({ ...DEFAULTS }),
        apply,
        save
    };
    apply(load());
})();
