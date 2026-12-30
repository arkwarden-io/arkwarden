# Changelog

## [0.2.5](https://github.com/arkwarden-io/arkwarden/compare/v0.2.4...v0.2.5) (2026-12-30)


### Bug Fixes

* refuse cmd.exe syntax in arguments of npm-installed tools on Windows ([#33](https://github.com/arkwarden-io/arkwarden/issues/33)) ([93acc22](https://github.com/arkwarden-io/arkwarden/commit/93acc22ffc4f0103b2de266ac087ea7aa89604e6457d69fd84f74055f23a00fd))


### Build

* **deps:** bump googleapis/release-please-action from 5.0.2 to 5.0.4 in the actions group ([#30](https://github.com/arkwarden-io/arkwarden/issues/30)) ([c795066](https://github.com/arkwarden-io/arkwarden/commit/c79506614b097c9129c0aded8e6bd3887a3c3a6e54cf4d2ddb5c73f4de4fd9f1))


### Documentation

* show the black and white logo in the README ([#32](https://github.com/arkwarden-io/arkwarden/issues/32)) ([17abfe7](https://github.com/arkwarden-io/arkwarden/commit/17abfe7429193c8326af610d146912ffa45f86ee6e93f90bb1c37511311b3d08))

## [0.2.4](https://github.com/arkwarden-io/arkwarden/compare/v0.2.3...v0.2.4) (2026-12-23)


### Features

* list arkwarden scan among the known tools ([#29](https://github.com/arkwarden-io/arkwarden/issues/29)) ([f0cfe32](https://github.com/arkwarden-io/arkwarden/commit/f0cfe32dabbca0e5fb0614e114e323b987c11d771af3923e00551d577db0bb53))


### Build

* **deps:** bump googleapis/release-please-action from 5.0.0 to 5.0.2 in the actions group ([#24](https://github.com/arkwarden-io/arkwarden/issues/24)) ([aa35a1b](https://github.com/arkwarden-io/arkwarden/commit/aa35a1befebf0d6797a80af532ca95a3cb238ef9b1983b1e534eccb7d778a0d6))

## [0.2.3](https://github.com/arkwarden-io/arkwarden/compare/v0.2.2...v0.2.3) (2026-12-21)


### Documentation

* link the documentation site from the README ([#25](https://github.com/arkwarden-io/arkwarden/issues/25)) ([a5b2988](https://github.com/arkwarden-io/arkwarden/commit/a5b29880bac00b2c76b9ab178d8f1fed61b68e98dab8cb01422bf03538150517))

## [0.2.2](https://github.com/arkwarden-io/arkwarden/compare/v0.2.1...v0.2.2) (2026-12-15)


### Features

* publish the launcher to npm and PyPI as arkwarden ([#19](https://github.com/arkwarden-io/arkwarden/issues/19)) ([43f5bff](https://github.com/arkwarden-io/arkwarden/commit/43f5bff1a4b7c6863da3c25dd8ea12272de8f5208d0952284f9abcb306bebe89))


### Build

* **release:** bump the patch version for features before 1.0, as the other repositories do ([#20](https://github.com/arkwarden-io/arkwarden/issues/20)) ([50a8a01](https://github.com/arkwarden-io/arkwarden/commit/50a8a01b9651cb302cb12f85fbd4704f63252243b6c8b534d734879eb5ff0b51))

## [0.2.1](https://github.com/arkwarden-io/arkwarden/compare/v0.2.0...v0.2.1) (2026-12-14)


### Bug Fixes

* run the Diagram and Blastmap .mjs tools with node on Windows ([#16](https://github.com/arkwarden-io/arkwarden/issues/16)) ([9104b89](https://github.com/arkwarden-io/arkwarden/commit/9104b897035e88078a9d5d24c71cbe6ee680ec9b7aa5a61f685ee8290c930183))


### Documentation

* say how to check a tool download and that verify is Import's ([#17](https://github.com/arkwarden-io/arkwarden/issues/17)) ([d9e3f10](https://github.com/arkwarden-io/arkwarden/commit/d9e3f108d84d84a2e77c7ddf8faa74cc0de894cbee27f12b5ea0443ed0c9d357))

## [0.2.0](https://github.com/arkwarden-io/arkwarden/compare/v0.1.1...v0.2.0) (2026-12-12)


### Features

* add ArkWarden Blastmap to the product table ([#14](https://github.com/arkwarden-io/arkwarden/issues/14)) ([93128ec](https://github.com/arkwarden-io/arkwarden/commit/93128ec954e24716797b33b940081deb08bbadc9949578440a9767517c7dc184))


### Bug Fixes

* keep the launcher alive on Windows Ctrl+C and report go install versions ([#10](https://github.com/arkwarden-io/arkwarden/issues/10)) ([3c706b6](https://github.com/arkwarden-io/arkwarden/commit/3c706b63717c141a1c601cce43aeabca24f14d149e1de370b16e09fe95a67376))


### Documentation

* **security:** add the emergency-release flow ([#13](https://github.com/arkwarden-io/arkwarden/issues/13)) ([852fd6b](https://github.com/arkwarden-io/arkwarden/commit/852fd6bc8b369819ff51181260750baf9b1772185015629347b9bfa6abb8ce57))

## [0.1.1](https://github.com/arkwarden-io/arkwarden/compare/v0.1.0...v0.1.1) (2026-12-07)


### Documentation

* add a trade marks section to the README ([#8](https://github.com/arkwarden-io/arkwarden/issues/8)) ([6716bc8](https://github.com/arkwarden-io/arkwarden/commit/6716bc848da7bdc4d42e8d5830210eb558d4e2a129f2baefa1a9eb99d1805d46))

## 0.1.0 (2026-12-06)


### Features

* add the arkwarden launcher that runs the installed arkwarden-&lt;tool&gt; commands ([509b004](https://github.com/arkwarden-io/arkwarden/commit/509b004756d80f5bb5c726ce60fd7286f9c5bf3e6cd42eae3be5d9506687a875))
* list ArkWarden Runbooks among the known tools ([#2](https://github.com/arkwarden-io/arkwarden/issues/2)) ([165dcf5](https://github.com/arkwarden-io/arkwarden/commit/165dcf5279cae1999994c2ecf6716c3b99050cf19e28987289b2c39015c4bba5))
* run Import's commands without the tool name ([8fe89d4](https://github.com/arkwarden-io/arkwarden/commit/8fe89d4b4f3f1220dbdcda0d72f8a936d189e63fd93db440ddf20d094c642f2e))
