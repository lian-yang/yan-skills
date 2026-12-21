#!/bin/sh
# 从零重做样例：概念图 → 主稿 → 换色变体 → App 图标资源包 → 总览 → 货架测试 → 核对。
# 需要本机装了 logo-design（npx skills add kaankiziltug/logo-design-skill --skill logo-design -g -y）、Chrome、ImageMagick 7 和 Swift。
set -eu
cd "$(dirname "$0")"
UPSTREAM="$HOME/.agents/skills/logo-design/scripts"
OWN="$HOME/skills/yan-logo-design/scripts"
TMP="$(mktemp -d)"

python3 concepts.py
python3 build.py

python3 "$UPSTREAM/export_variants.py" kit/faro-symbol-color.svg --name faro-symbol --title Faro --mono "#0F7C80" \
    --only black white mono square favicon --web-icons --out-dir kit >/dev/null
# --web-icons 顺带出的 Apple Touch 和 PWA 图标是白色标志压在透明底上（没给 --icon-bg），iOS 会把透明填黑。
# 带底板的那一套由 appicons.py 出，所以这里删掉。
rm -f kit/apple-touch-icon.png kit/icon-192.png kit/icon-512.png kit/maskable-512.png kit/site.webmanifest kit/head-snippet.html
for family in wordmark horizontal stacked; do
    long=1200
    [ "$family" = stacked ] && long=800
    python3 "$UPSTREAM/export_variants.py" "kit/faro-$family-color.svg" --name "faro-$family" --title Faro --mono "#0F7C80" \
        --only black white mono --png "$long" --out-dir kit >/dev/null
done

python3 "$UPSTREAM/render_png.py" kit/faro-app-symbol-color.svg --size 1024 -o "$TMP/app-symbol.png"
python3 "$UPSTREAM/render_png.py" kit/faro-symbol-black.svg --size 1024 -o "$TMP/mono.png"
rm -rf kit/app-icon
python3 "$OWN/appicons.py" kit/app-icon --master "$TMP/app-symbol.png" --background "#0F7C80" --monochrome "$TMP/mono.png" --title Faro
python3 "$OWN/measure.py" kit/app-icon/web/icon-512.png --tile

python3 sheet.py

# 货架测试：三个概念和库里的效率类标志并排，截出那一节
python3 "$UPSTREAM/preview_sheet.py" kit/faro-symbol-color.svg concepts/a-beam.svg concepts/b-signal.svg \
    --names "灯眼 o" "光束" "信号" --brand-color "#0F7C80" --refs-industry productivity-collaboration --refs-count 6 \
    -o "$TMP/preview.html" >/dev/null
python3 "$UPSTREAM/render_png.py" "$TMP/preview.html" --width 1400 --height 9000 -o "$TMP/preview.png" >/dev/null
magick -quiet "$TMP/preview.png" -crop 1400x620+0+6690 +repage -trim +repage -bordercolor '#F7F7F5' -border 18 -strip shelf.png

python3 "$OWN/kitcheck.py" kit --require faro-symbol faro-wordmark faro-horizontal faro-stacked
rm -rf "$TMP"
