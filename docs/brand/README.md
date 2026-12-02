# Icon

`icon.svg` is the source of the integration's icon: an original drawing of a cooking pot, made for this project. It isn't RecipeSage's logo, which isn't licensed for reuse.

Home Assistant shows `custom_components/recipesage/brand/icon.png` (256 px) and `icon@2x.png` (512 px). To rebuild them after changing the SVG:

```bash
rsvg-convert -w 256 -h 256 docs/brand/icon.svg -o custom_components/recipesage/brand/icon.png
rsvg-convert -w 512 -h 512 docs/brand/icon.svg -o custom_components/recipesage/brand/icon@2x.png
```
