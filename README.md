<div align="center">

<h1>Structures</h1>

[![release](https://img.shields.io/pypi/v/aa-structures?label=release)](https://pypi.org/project/aa-structures/)
[![python](https://img.shields.io/pypi/pyversions/aa-structures)](https://pypi.org/project/aa-structures/)
[![alliance auth](https://img.shields.io/badge/alliance_auth-5.6%2B_%7C_6.0.0a2-blue)](https://gitlab.com/allianceauth/allianceauth)
[![CI/CD](https://github.com/Redone0001/aa-structures/actions/workflows/ci-cd.yaml/badge.svg?branch=codex%2Faa-v6-integration)](https://github.com/Redone0001/aa-structures/actions/workflows/ci-cd.yaml)
[![codecov](https://codecov.io/github/AllianceAuth-Apps/aa-structures/graph/badge.svg?token=yRNDqovwKm)](https://codecov.io/github/AllianceAuth-Apps/aa-structures)

Monitor your EVE Online corporation structures and get alerts on Discord.<br>Built for Alliance Auth.

**[Staging and upgrade guide](https://github.com/Redone0001/aa-structures/blob/codex/aa-v6-integration/docs/aa-v6.md)** · **[Documentation](https://aa-structures.readthedocs.io/en/stable/)** · **[Discord](https://discord.gg/zmh52wnfvM)**

<img src="https://raw.githubusercontent.com/AllianceAuth-Apps/aa-structures/main/docs/_static/img/structure_list.png" width="700" alt="Structures structure list">
<br><br>

</div>

## Integration prerelease 4.3.0a1+jaka1

This fork builds on upstream 4.2.1. The tested targets are Auth 5.6.0 and 5.7.1 on Django 5.2, and Auth 6.0.0a2 on Django 6.1. The PyPI and coverage badges refer to upstream.

**Existing sites must migrate Structures through 0012 while still on Auth 5.** Drain old owner jobs first. Read the [ordered upgrade and dependency pins](https://github.com/Redone0001/aa-structures/blob/codex/aa-v6-integration/docs/aa-v6.md) before changing packages. This is a staging build. StratCom is optional and disabled by default.

## Features

- **Structure list**: Monitor all your Upwell structures, customs offices, skyhooks, starbases and jump gates, with tags and totals per corporation
- **Structure details**: Inspect fittings, fuel and ammo of Upwell structures, taxes and access of customs offices, and starbase configurations
- **Public customs offices**: Show your members where your customs offices and skyhooks are, and which customs offices they can use at what tax rate
- **Game notifications**: Forward game notifications to Discord channels – structures, moon mining, sovereignty, wars, bills, corporation projects and membership
- **Additional notifications**: Get extra alerts on Discord for low fuel, refueled structures and reinforced starbases
- **Timers**: Automatically add timers to other apps like Structure Timers, e.g. when a structure is reinforced or a moon extraction starts
- **Permissions**: Define which structures users can see, based on their corporation and alliance
- **Multiple sync characters**: Add more characters per corporation for faster updates and as backup
- **Service monitoring**: Get notified about invalid tokens and failed syncs, or monitor the status with third party tools
- **Multilingual**: English · Русский

See the [documentation](https://aa-structures.readthedocs.io/en/stable/) for all features, installation and configuration.

> [!NOTE]
> Structures is an app for [Alliance Auth](https://gitlab.com/allianceauth/allianceauth), the popular community platform for managing EVE Online groups. You need a running Alliance Auth installation to use it.

## Related apps

These apps work well together with Structures:

- [Discord Notify](https://github.com/AllianceAuth-Apps/aa-discordnotify): Forward Alliance Auth notifications to users on Discord, e.g. when a sync fails (not needed for the game notifications from Structures)
- [Structure Timers II](https://github.com/AllianceAuth-Apps/aa-structuretimers): Keep track of structure timers, including those created by Structures. Version 3.3.0 requires Auth 5 in this matrix

## Support & Contribution

For bugs and feature requests, please open an [issue](https://github.com/AllianceAuth-Apps/aa-structures/issues). For questions, join our [Discord](https://discord.gg/zmh52wnfvM) server.

Contributions are welcome! See [CONTRIBUTING](https://github.com/AllianceAuth-Apps/aa-structures/blob/main/CONTRIBUTING.md), or discuss your idea on Discord first.

## Credits

"EVE", "EVE Online", "CCP", and all related logos and images are trademarks or registered trademarks of CCP hf.
