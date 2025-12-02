import re
import os
import subprocess
import glob

# === Step 1: Convert CSS drop-shadow() to SVG-native filter ===
def fix_svg_shadows(svg_path):
    """Convert CSS drop-shadow() filters to SVG feDropShadow filters."""
    with open(svg_path, "r", encoding="utf-8") as f:
        text = f.read()

    # Replace CSS filter syntax with SVG filter reference
    if "drop-shadow" in text:
        text = re.sub(
            r'filter:\s*drop-shadow\([^)]*\);?',
            'filter:url(#dropshadow);',
            text,
        )

        # Add SVG filter definition if not already present
        if "<feDropShadow" not in text:
            text = text.replace(
                "<svg",
                """<svg>
<defs>
  <filter id="dropshadow" height="130%">
    <feDropShadow dx="0" dy="1" stdDeviation="2"
                  flood-color="rgba(0,0,0,0.25)" />
  </filter>
</defs>""",
                1,
            )

        with open(svg_path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"✅ Fixed shadows in {os.path.basename(svg_path)}")

    else:
        print(f"ℹ️ No drop-shadow() found in {os.path.basename(svg_path)}")


# === Step 2: Export with Chrome (full renderer: emoji + shadow + CSS) ===
def export_with_chrome(svg_path):
    """Render SVG using Chrome headless mode to PNG and PDF."""
    abs_path = os.path.abspath(svg_path)
    base_name = os.path.splitext(abs_path)[0]
    png_path = base_name + ".png"
    pdf_path = base_name + ".pdf"
    file_url = f"file://{abs_path}"

    # Chrome headless command for PNG
    png_cmd = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "--headless",
        "--enable-gpu",
        "--run-all-compositor-stages-before-draw",
        "--default-background-color=ffffff",
        "--force-device-scale-factor=2",  # Retina-quality render
        "--window-size=1600,1400",
        f"--screenshot={png_path}",
        file_url,
    ]

    # Chrome headless command for PDF
    pdf_cmd = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "--headless",
        "--enable-gpu",
        "--default-background-color=ffffff",
        "--window-size=1600,1400",
        f"--print-to-pdf={pdf_path}",
        file_url,
    ]

    print(f"🔧 Rendering: {os.path.basename(svg_path)} → PNG + PDF")
    subprocess.run(png_cmd, check=True)
    subprocess.run(pdf_cmd, check=True)
    print(f"✅ Export complete:\n   - {png_path}\n   - {pdf_path}\n")


# === Step 3: Main runner for all SVG files in folder ===
if __name__ == "__main__":
    svg_files = glob.glob("*.svg")
    if not svg_files:
        print("❌ No SVG files found in current directory.")
    else:
        for svg in svg_files:
            fix_svg_shadows(svg)
            export_with_chrome(svg)
