# 怎么接进工程

## Android

1. 把 `android/res/` 里的目录并进工程的 `app/src/main/res/`。
2. `AndroidManifest.xml` 里 `<application>` 写上 `android:icon="@mipmap/ic_launcher"`；用了圆形图标的话再加上 `android:roundIcon="@mipmap/ic_launcher_round"`。
3. 工程用 Flutter、React Native 或别的图标生成配置时，先改那里的源图再重新生成，免得下次构建把新图标覆盖回去。
4. Google Play 上传用 `android/store/play-store-512.png`，不要拿前景层或启动图标凑数。

## iOS

1. 把 `ios/AppIcon.appiconset/` 拖进工程的 `Assets.xcassets`，替换原来的 `AppIcon.appiconset`。
2. Target 的 App Icons 设置里选这个资产；工程用 Icon Composer 的，按它的流程另做 `.icon`，这里没有伪造。
3. App Store 上传用 `ios/AppIcon.appiconset/icon-1024.png`，它不带透明通道。

## 网页

把 `web/` 里的文件放到站点根目录，`web/head.html` 里的几行放进 `<head>`。
