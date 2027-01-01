#!/usr/bin/env python3
"""Apply the Material visual layer without replacing personal settings or bindings."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import runpy
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent
# Exact shipped revisions accepted without overwriting personal edits.
LEGACY = {
    'waybar/ai_chat.py': {'277389ebaccce5c6712ed038d993569e67ba64b6721db66595c5814c047f7798'},
    'waybar/message_input.py': {'2c33ed6b98f120aef16561ee7beb57a0e07acd9c4df67b976c6e4ffd590c3724'},
    'waybar/ai_popup.py': {'7a34f4bf9b5e2e29bd54d1e616bc3bdeee6951f2cc886c249f2f6d7021251711', '86bbd23dcd6b748c62db754be521bc3a958bc90ad383d43ed71763ca8febf08a'},
    'waybar/translator.py': {'12c830cc1edf17be4c24510b5d695edbd91aefbf761fce4a0d168cc2fc75a0ee', '2f7ab5e5d6b07fdcba3605d608ace60a6e39c240112be3e4af77f46d38d365cf', '99a8ba5d2ce47d154c585901ad810749e4b32be385032068cd0823bbc82f9d66'},
    'waybar/translator_popup.py': {'49290f6bd335176ed39bf0043dc029c29c22e4ac951277967c9202ae6f9b00b1', '1e9fae2748dc8f08cc6b3a764125ee30a0b41a247c9b89b483002e8b275b3679', '196f4d94266e0be8f34e533b976640e3c7de519f2fc21d9a1a9608cc7dfbe467', 'f50b4e00db58059258f357ae18fef57a1fcccf786bd2f9c41836b3617b17d29c'},
    'hypr/material/panel_editor.py': {'78ce90443c94a8f4204623acbd60fd4ca993fa33e3fd05b34a9aa154afb471d7'},
    'sddm/minimal-hyprland/Main.qml': {'8f2e20ed6a4d0c57fd468d1e48dfc9657b44d1e59c9f2562f169d9cd31264334'},
    'waybar/settings-logo.svg': {'df99b9ba9ebeff0ec3a31c0d951e2f41411407494c3ffabfb159463f2ff901b0'},
    'hypr/material/keybinds.py': {'0b9d60c2fbb2257f7ecfda53509f2d8bee51efa587b0c3c9608134293d661063'},
    'hypr/material/dock_config.py': {'aa141ef03a2d1b91636b396ab85bbe3eba22b4ed7a3317f29bb242743d875cf3'},
    'hypr/config/keybinds.lua': {'39b5c03d1659a8b69b00e7946090958d532700dc4d068f99ba2e594af9c80ba7'},
    'waybar/workspace_overview.py': {
        '3f98ecec6cabe5efecfc13a475bae25c545512d8c238c373543fbe0b7ecba08a',
        'c7dc5f722ed087c9161135274b95b0bd492220f9f8295071efe0dc5b192ed22c',
    },
    'waybar/workspace_session.py': {'ed3e78dbecf62da7a4e77ed84f2b9e024defbff295f1c86eb0fd501af58e2e96'},
    'waybar/config.jsonc': {
        '75a9116cfa7015ffc8be4548f07b21a7b2f5497f69f30ae7287b12ef3f091551',
        '03c0ed0da63a56b55f679ed0eb18589eef83c1aa4417b7384b6e91640ecb9ea1',
        'b841606fa619be5e096d29b75191c62c493bf37642158571e14e04fe23650c3f',
    },
    'hypr/material/desktop_backup.py': {
        '000ff8300cd677fa96beff6662f9d4041d7e4e6886edf99a0497cd6198acfa9d',
        'e207e55d043a7f250e0c81980f78114f52da052b1ea79277ffcd3a9e650014c1',
    },
    'hypr/material/system_overview.py': {
        '1e2375768623ab2671f00c4a78333f82a3ad9f54b7584e08fcf310d7543f05ae',
        'e942e9320c2648d2ef6815a07f4b069520c3570688fc7d5a8d81c2fd0922ae31',
        '09f7524f4fa8627a249eca1968d923ea2d3eccdc57e1279963e4539baa19aa23',
    },
    'waybar/headset_view.py': {'11e7fde30c5a7b11587f04f97c5f9423c5d379ac3489418674f4ed8cf3579ff9'},
    'waybar/server_popup.py': {
        '11873fae93eb9a3a055667596bb0ae64e75b6e855878df5a5cdc5a18818cefaf',
        '52ee0692c22f51fc2fc453d8b2e376863d1bb3d7670f6de4e69d019b565697f1',
        'd8d2358be18d64ae8f566ec8087827f1f8169e591d51cde32ae47baf4cf03c9d',
        '5e78109e55b4b8ab2c36f6e5522caed59c66c1ef37bcd790c506fb134b2d1117',
        '09a3b1726ebfb33d4bda40e478826c5b92f808ed72914b3fa25041e52c3dde90',
    },
    'waybar/audio_popup.py': {'2ce4342d4def59afd4d57fea44a73a6cd3e95098ee636827f1fcc5f13341c1b3'},
    'waybar/weather.py': {
        '2e623dd672597e48cfb275aa951da56a5b2de2ae41c30982e094e132a42d8005',
        'bb98c3d19d79a40f982ddb9283287cecea782e32e0fdcb890f5a8758f0347284',
        'f27e8dbcb86d9cd1267b12dae86b789b9dcad12df6d4f227bcc6fb9d40d36e8d',
        '687aec59eb5cc193fe252c0eb331380687723ae1d39692b8953dfca1f56c49a3',
        '03b96cf48cd90079d7bf4f5826a65c10a46637765c40f0bce2ecd8be7e889304',
    },
    'waybar/weather_card.py': {
        '67daf7494fd5ec349bd60a3959b22c088f5a561ab7c84384447500a3630e3bb4',
        '47a3617e063aded15997dc585e0cb864341ac5ed7fc02fd5027a456bdc7ae9c4',
        '579f17eeeed609bdc67142f262579aba30197edd6ad70ac65fb9d8199800abce',
        '944b69a13a6f0ef1ea82a57d7837bd4ca137588f2be91664e746e149806ed126',
        'c45b8e30cfba1a70caa2527770be6e19a24da7cb78cb4012dd7a0a6af3423dcd',
    },
    'waybar/vibe_audio.py': {
        '65bd2311ea3f558a6c806668e170afa82a10782193225bec27563ed6b7410d38',
        '1c58cc3ffb836ab83b0135c9190f4e34d286f90947344d84fb0aa6371f4e4414',
    },
    'waybar/vibe_media.py': {'d7a64691c0c4e0dcf232ad12820f68469b4c8317894bc92fd6d71ffe90508b04'},
    'waybar/vibe_popup.py': {
        '8fbc54e77d3e04ced8f8187277eac56ec84adf824c17e668715605b24e19fbb1',
        '97e45e75b25abd16898b6ee56560108ef30df24962ec65e46cf0b546820479e6',
        'e64bc176fccf4f2ae4190ee78ff165b96c0a960a31e211621f1dbe3d935cd703',
        '789acc816a8fde5d90cb97d3b9863a15e1acc687d80fa33be8f6e042cfc335bd',
    },
    'waybar/vibe_sfx.py': {'d9037e74d5be97c31dbf8214d3670d95a1ebd2d51643c54046e8cc745358fe32'},
    'hypr/config/settings.lua': {'162552e19de5a9d643ffbec5e033b39064691b75873c5bd25a0903fb8bd6424e', '3b70bb1dc90a9108ac59a9e9fb8b941cce7ffa327b5d6deff12d37035805f786'},
    'hypr/record.py': {
        '9984147b6bffb1649d229c7f7231f136e3536ba189e0a580a328a040c009f42f',
        '5d14a8f53a3af60724adca8db46a6b7da111ecb1844412be10efb3c097f41790',
    },
    'hypr/clip_media.py': {'2feb58cbd353ba0de3299dbd1a63738b77b67328e8adc1d9dc1ecae39d496cc8'},
    'hypr/clips.py': {
        'b369e34ad53ed3613412fe054976ffb533ef44197931398a9b9f4b1dafc1d499',
        'a1b9a8d88b6d5631792369c435964ebcfa605eb19f4cbe73a0d6eaca185e4bb2',
    },
    'waybar/media_popup.py': {
        '3b16cf8e68346cc20c369ac831f03a401e2243e3298b72772af3fd6c38803f24',
        '633c5002dc4b256c6d5b807a791eb00431afe8779caed0205c36ad28cb041adc',
        '0cc86900198ee4076dc443c0ec4006fa5462150aa495a65155081bbcbb2c2606',
    },
    'waybar/system_stats.py': {'d745893ce59faa589e99d7a3f34f8f237e2596341d9edd55ff1954046f022ba5'},
    'hypr/hyprland.lua': {
        '0dab1028b6346ce0ef63d9c6a50935562548ce78a4db5f65baf92e19c4d4b579',
        '1a20b47d1f2649e35cb9bc746f9ee08915d231fd3a9e9486c9abf8056e5c8053',
    },
    'hypr/material/bindings.lua': {
        '0146c8deb4d8c0a59bbc95803a0a23772d8728f33f7e12c1166878802ed4a386',
        '14031f1e35e2c1097083da067c2841ca2b435bb049412f12275b4f9e0514c7d6',
        '20ba0067c501482dc30af31b13f370fefcd219ecdce6d5b367a864769fdd2366',
        '72de065a9c94c51b96342d508a1b1fdcaafb1ee742154254011ad4c522195553',
        '19de0b74463dca5c71b81047dd4f328cd3f1fb9e19e860e866a6386d90a28848',
        '9fca0cd435ea6dd96442a362137c50641ca8f7d12be5df07d17f7cb3258024da',
        'a0b8e80ad366a5a37b612d4f184ffde5922dab9f0b873cf3518995b2aa3f1518',
        '7c55b75e93f2cd9400fccb4ed49465dcc0d5b858acdff8982ad265e0318a66bd',
    },
    'waybar/notification_history.py': {
        '26d17642976f710d4dbc7b03355044f4ed50189dffc6462935b038c431b0e076',
        '93b65a4e4ff0f0314a7919e88a7174b3159effbfbdc517dbd82d2f5cc6b9ced3'},
    'waybar/notifications.py': {'96ee49647a8946ae1a5979ce5ca96702c1da14eae91c8ca8a9b034431487a888'},
    'waybar/activity_popup.py': {'9fbb0493baa40c62c45c3a5e315b4fd1a783b2fccebe113a6f6a881c3e9e5d4c'},
    'waybar/app_activity.py': {'885882a4c595009deef1915afce469b85147f0c75f0069b455b83984a7275966'},
    'hypr/material/settings_backend.py': {
        '115b0dbd2ee06d117d282d5486de62405e294d0b5f4567672463e2cb938d7b37',
        '7bce812206cb6ecb5e06476451c388770e19e327d941caf591a395c989ea6925',
        'aa64b19e2d66fdc74ce76eb7e7fc6f1a0efd052ecf8213a654a2470c9e7b285b',
        'dfa70d656423ab21ec48e8e6d5eaff079522fe3e224db109fdf05e226f34737e',
        'e52d284b8ca6a6bc7a3aeba784c0e9b1491a659e491066f867ab83caa22e51cb',
        'a5731ae66570c101115487515e5fa4ef3cfdf4c2fe75bf2161a2d25ef1928863',
    },
    'hypr/material/display_settings.lua': {
        'd124bfc795d039401b22089bc0961a7343e0acf0357b8d6b0a8d4b8b15094428',
    },
    'hypr/material/display_manager.py': {
        'db15a6c5b0396a8d1d9d2d869f160293bc78396ebb37fe8a43bb04d5855d9ea4',
    },
    'hypr/material/lock_layout.py': {
        '5efa4fadf2128b5b54cf6af05b5beb88aa1584f9fb23c29a7f0c26df6a3629fa',
        '635e2ec6c53929df8542005abcb7001109b890ace1656e24634e58ca5fb82038',
        'b5da3707c080ad559e29f1c66aa85d9de482cb7cf0e35f62febe48fbe4a9b11d',
    },
    'hypr/hyprlock.conf': {
        '9d7b3f5bcda129f7427cdc59fdf141d601a22021844059310f508a88dde7fbce',
    },
    'hypr/material/widget_feeds.py': {'076eb50244a8a738c21c692fdf706db96743f6d62a4eed23d9411ffc49ae620a'},
    'hypr/material/widget_layout.py': {'2052221b40348f8f62d62f851a045b626952b400742fc9c2bbc40bf846f9f240'},
    'waybar/github_commits.py': {'2a792ae7decf222530fd90a5a3f532f8f578ffcc337d4fa760548fbd99a32a78'},
    'waybar/github_activity.py': {'cab17fc60711b97139a042364b4aef7bb258daa48771dac3f111623d7e040db3'},
    'waybar/system_panel.py': {
        '8ff09eb142efbcf74ce2530172254879aaec825a6b1b788f348036bd3826aebe',
        '6c913c007a7468de9012d2fce34e218f5837be539c345d8bf823556364b8fec8',
        '92d76ff2fd2cbd8923eb42b199782e3e2c0a984e6207db2063006bf7338ad766',
    },
    'waybar/palettes.py': {'a0d8bd4714c4e526230157a060b7be465280f67ead02255c6157896eb8ccaa1c'},
    'waybar/wifi_status.py': {'4b04324abfa7249dced9adba6b9aa12f5c6d4190d64ddd6fe4dff539ae612e33'},
    'waybar/wifi_popup.py': {'6f784f6bee82739aab5431aaa1545d7110fb9a860c36ba24d816bf2b3f385e37'},
    'waybar/quick_settings.py': {'0d1f8f307f5c075838964c82108b0c7a6422fc10ca1b55a5de130e8aecfcf252'},
    'waybar/clock_popup.py': {
        '2875f11e449bdd8ff6f007408931a8fd801dc3803d781cfaf0b411b972009648',
        '6bbab6e30d7e6ae1843ef877106b7632c4c6f881ae03e4b8fad69554bd42026d',
        'ca743c1a0634a875d6171bc2796aaafc7ec85ccd2703f5ba7587de2879c9bf9a',
        'e8a3d10c58e10089b10c9c9d3866b0575bbc3b164c5208f743312ea2f815c95f',
        '8546b24feb9a307c3b928770a9a91ff4b525464eee0676d33531b7dcd2806c05',
    },
    'waybar/vpn_popup.py': {
        'b0b24c0fc32bd0c915f7fece7d4c619bbf65aae2c01ebbe65dc7735ea79c245a',
        '10e69c084a3b2ae56a87a9ad7375e2c0cfaf5761d86f023e70cc4193398a49e4',
    },
    'waybar/popups.css': {
        'b72ed8085843668accfef5c0653a6426d7732ee556c05cb5f13bbb4116f62191',
        'f315dcb7be334414b8ff9968834284bef429028601f0c142c232aac33195dba9',
        '4c61a9c8af95b7f7697f645d305c622cf3fc1db4d452ef4254770335f0a7ab70',
        '0c41e0551856c213d54934478f1d64a181c8241ba53058bb7efa5e1d1798edc1',
        'c51cde01d4a491cae669a9f2c87a75ecbacadd40f81567f0e6746019b8d44eda',
        '06ed3cf25e97d31f5cca7b56e7755ff8a30e7f4abfc4cf1ff0347a5511c2c697',
        '18fee42b9a27e00c71f93329a66e6db33ed3ba2547aa70f156a3a9e13741408e',
        '7ce90bc05b8686ecf838ecc997c5ad03a16c266799ab27b64cb3d451aebe29aa',
        'b6d5fb163d9baa2672106bcbb725611eff92b7c496a0afdc36a6dfef85d90e39',
        '9c1a434dd48e007324e1788a20738be80375cea685dbd9e6be2ad04af2cd083e',
        '5d0c0e6eec6f0e85d8b54396bf3f1567773a1d62b764243af81112a225640614',
        'cace51ae34985e5f84e89da99ea960c4cd94eb30450c2356f73cecaa3011b3ea',
        'a9c81024ee5041b87f8015eaefb9cbab0e775ff6cc6737f43c368f0e409a5fd2',
        '0371bc2231e68bdedec7e854b407b105a74edba3b14936ceecec2aee715796d9',
        '248699245bb5e2270f53fa2496abdbf8cea956cfb015da7781930d093611f55d',
        '95ec29713eaadd42c3d8d69b7b76f3465eb014320b912ef20578e8161c665ce7',
        '671666f249aac3686c98201472363745150cf92e13af690ce33780bf83744a24',
        '924fa47c601c705b019e061f129af9eb0a1acfab8832050529edacaf0194be77',
        'd649819c0a4293951c0aa5e2d3d4c369b41c2aaae6350c430ac629672e38d090',
    },
    'waybar/WORKSPACE-TURN-LICENSE.txt': {'1f6ad4edae6479aaace3112ede5279a23284ae54b2a34db66357aef5f64df160'},
    'waybar/wireless_battery.py': {
        'c5286fbc8e349c83026bf0a6b7dc5eb74da62270d32958bbf985c884a6a1b636',
        'f483181fd266451b65a502194b66966e0e775f2ac11debef7c6891e62b80cb2f',
    },
    'waybar/style.css': {
        '7a71bec386db1cf64a3d977e7eec866f554000bd2c182df2fe1d29208bd9caee',
        '5142fbe0de41e75c345473d4d465de6cc923f05468e481c000c45e91c986f40f',
        'eacb2ae4d9f24c6a9b673bf9d44607f1c56ce44156bdb98896a41bfc9ff6fa1f',
        'a64208f96ff49feff358c4c8792fcb711504f03b4d5424fb4a51a42008ea2f78',
        '086bb23cff0046e77200cc0ca93f5f6a857dee2a219a43da5c80757cfc1f025d',
        '3b3ea5950f58bc72eaf1ab57db431d452842aaec72c45e45c0c98d875a3f2d5a',
        '55807c290b83b34651644c9ee87323b0347787a90dcee4c40b8b95beaaf657e0',
        '01ac853d4a61280ed8004df2f2f80956886ccaca4436a64d8490c7dc304aec0b',
        '217194316e7bc7e0712f8a98007278a99a3c5f792e8fd5d6769a169c3f28abbc',
        '37f62a6b3a72f3ee43d74a13388a4222b1507951890271d208a507ea9c1a140b',
        '74ccd81936d20965239c9d08e8ceb8f5d331ad2f8a4b4e79ee63e3d1773346ab',
    },
    'waybar/workspaces.py': {
        '1874a715fe60e9ab0bca59fc4d98d43df2b56f50502b82b711e0f6359a00e440',
        '96d0f9d764cb0198bcbb1b543506f0e59c04ba2c2afcef2d7d86e3e7bdee4d63',
        '0859788bee13e2c60b85408ec787697c3560ed41f06b27277f7058ff77a61d74',
        '77ddf0f4f53bc76739491e0ea9da550e4905af0d06c32718cf3db5438ce0928c',
        '524ad0476c1b3404c27ce7e1abbb46931f1f7088676251cef9c876e6bd2dc677',
        '117befa6e661230c179ed28aacee5d6e2ad0031dfed390243f91ec3aa6ce2cc5',
        'f957ba5c46cb27c8e31793dad7d43fac7a4ad7c2a833179b2734854f3eaf20d8',
        '99f256d5858970a6a973bc96037ac6ae1c6a0323384fd3992d9b075a05fe6d80',
    },
    'waybar/workspace-turn.ttf': {
        '68a442e3f75ebd6d4d9705339ff581510c38ea73ce2bf27e55e13460840d6426',
        '0365aec091df4ecccd05dd0d2c77f4b87b86a69a930595267a9808f595eec6ad',
    },
    'waybar/typing_sound.py': {
        '2451e02f3654c4e504171f540a281d47be6069ec7d7ab9ccb8ba86c29a46f2bd',
        '253d0614da5e2ccf73288545b890e39d6f13c7db38e87793877a96de23cfca4c',
    },
    'waybar/server_status.py': {
        'be10720f43e8b1e2e0b435975e2cd015a5591210e30c3acf561c8433ce8b6171',
        '1acb1ff1653e189e70abb9649b81817a2cbd6fe9765c9a86b1da294001b1ffba',
        'f6f3d41097c979f0864564b86cba1c17c2e41f520cc55e06ef22f1c32ab2a1a3',
    },
    'waybar/popups.py': {
        '9361230765fce8754df29567b8aa251bfdb19c2cd628c78e8123045ffba74766',
        '0d2be66a271cd7e85df1bcff6628d2041ed417da66ecfe1a4eca9cd95678fc27',
        '4855ae1f2f643cf41e5cecd0dae8b62230292b99fa6f84a4a1dba3791b8bca31',
        '8391e9bb1cec0057998ecbcb9e9f75cb1bb0a481fa3f735954ad793337defd67',
        'f7ec58e7096ed390d09ca4da627054cd3c749afadbdf407ae7fec2293f6e10f8',
        '8de846dde764afef0e83e115e1942991d1b3a3aeab9a16e3a983e7c0d491ed27',
        '9ef8a6f8a927c8854200498c7ac489f0aeb53cd73a530ca043b88edac887b821',
        '4f1ae24a0b1fff5762775790dd4218246fdf85fa6624f5bb3a7fd3b82c31b7b4',
        'e38e33ba05a1ea441958a3ce27367def095330822b088b1ed01d073d239c4e4f',
        '811e380e3dd3b6b214353993ab7c559ef6bf82aec15da1d83faa321b4baa8677',
        'c9ee2400c186c4cc6126f17e918f2a1533a8d65b5089f3b087317df11090b7c3',
        '55bd41330051222910d526dfd658c6623187abf6de6e4481a1882c266e457f85',
        'bd6e7c543b43b3bb3a882e047efcc4f002b0be83fc7309a7b0cfb7177992d877',
        '7213d788871f14f729e9089972016174cf88cc7706528b12b0b475fbf36fa8e6',
        '7a728a36652956568eac5ff69372261dd0ab288368a095f016cd874a2293c4d9',
        '76b354d015b6bfe324f0779c1f060630efc719516b5b2d5b3e041f23011710b2',
        '47f28bfc3691a4c3b7064107993b65c6c822cce74d1720c26474a861ec990e00',
        '2b13a1d6b0ae3d1c59ded2c59fb9d33536e38962e2c987cedf97d9e0e52c42df',
        '4712d89ede1cfee238ca13002280bdf182b3bc671b3b49d978d11d2ff4bb0743',
        '49db7df7cc47eb54e59b49a8174db3397efbe3924afa7a305c15c3001eeb66a4',
        'b33692f8f03a59f285b56365f3ba27fa34c7289177f155447c32a75fc796f7ee',
        '4e5e92654e535d5e1b95d9077f65d5a680897503246c5a82bbe4741ee7353169',
        '7e6d9e7375bfd2dbf3e9786950d7f54415f7e3946203160ced9b0a5695ad1fbc',
        'd83e6b8cec99c19078311994762d0c6fbc2a9f8ca873b6a175ab8b6480247933',
        '83c60da7181ba74d578d61f6a8b020fadde904278f8f8bcfc048eeba4d714555',
    },
    'waybar/popup_position.py': {
        '46221417a1210618bbef08537933f35066b166d8c7f1a68a01887162a8726ebc',
        'f81edd5cdacdf53b2a708c97516ccc348e9db64e4bebb18ba521db7a7f82fcc7',
        'f627fb745d66bc6cf712ed61ad660a70deb3cbc1fc2b90b8c6251ae10c22c6eb',
    },
    'hypr/material/launcher.py': {
        '07e06e4fe6ddf51a9126a5b1e7691a5405f527f80e31ef3352aa99f02ba96dc8',
        '708c03330f9b98cbc2a4ac2622cd16b5db8b038e6e2631c4a4cb1a96e831e00b',
    },
    'hypr/material/wallpaper.py': {
        'e04896494167865e66bea429ecf33397b4bf93cf8ef8b3bd76d3bb7d9fcf4a55',
    },
    'hypr/material/wallpaper_library.py': {
        'd61be49f024bdcd32005b7cdb775f03cdf38f6750b0298681662bcd693780f65',
        '6580d5ff2d320b86a62c5a6abb7c1d8aeab39d6c030226953dd5c0503a7cc8b2',
    },
    'hypr/material/wallpaper_picker.py': {
        'ed59438f6ba61a1d887a293aeef4e5166ae592eac07d291c1f5b8950fd869929',
        '3846be1f36ef6e8bc0948406f52d2903fc47148c5cd021a3831084ead7be6316',
        'b22a47279d19eb016b41b220fbba7dcc65f7e458ccebb051322a10a55a4f8f7e',
        '35282cc8820f86a37862892c2b09bb516b33c5a7bb631399de0d15f5704710bc',
    },
    'hypr/material/widgets.py': {
        '395c5af134aef79ac9522108e5016b0e080b59f2cfc86d08d5c8e4c130a4c36f',
        '41a8b6b38a2a212e5176da02d7bf1430f884ceacd46b088290d0e47727dfe2b3',
        'a7abf445dcb823bf4b10c4493530279f6f4e7aa650c405a95169c156f0ea0560',
        'c327da59586c2486a3cabfc0fd4b36846a1e6be80b540d1cfb9d589ea48c3eef',
        'fedbf798a9da08ff48660e93cb74c592341128ab6333e60f7aa6f9b6705543c5',
        '262a64a838432273eff982e4141c828a5a19f2c8b3b1ab2fd007e16bcf4576b5',
        '36b157cf56aaec5876f49db8b68c729e90fbf6ea27103594f3d0a17c6fc08d7d',
        '4cd41be97ffe44b0ff8db304868d3a394d5dc43ea53581980988a3818cfeb1e3',
        '20d5e327215af998bea61ac99df64d60012f7d3df91c7902c7ce25a4e2e710a1',
        '09aeda1b05565ed5fd33eedb1543f5c9f779dea599f000db80bfdc2f5dc132e1',
        '91edb4b82c84bdc890daf4a36875c3b77dd4fcddb47fd5a322403b760484e7f9',
    },
    'hypr/material/settings.css': {
        '249b3c45002b08963812b54f1c51d96cf0d9b55b331e14e9c447967bd3c84387',
        '4407e9459579f073f4fe2a8f0572ddd8373de3ef9454cea33c72321db97411df',
        '4d8adaa8e793cb9fc2c3c1ebefc354ed6947f763f178cd2ed9944f6f1e50240d',
        '9fc1b7ae9e3d4931998f6308728d2522cce32fc03f14f8fb56f7e54681d5cfd3',
    },
    'hypr/material/service_previews.py': {
        '6ca2a768495be28b4a01b4f4e0ec5e72445221bfe239e83233959f609f95322e',
    },
    'hypr/material/settings.py': {
        '75fc6ac10b4a1c403c4866cb6e89b0784651435a6e910c6cb9cdb12f263b474c',
        '5a1989cc968b21221f1ee5215c3b2cbb848b6a8bcdd07bab610053472187d605',
        '51928ad8b34078499eb22df2085aa2951ae3a2e317b3fb83a3c438bb6a411302',
        '025ef16030f73fb2a65d9cdcf0260adb121c7e67e8e5e5fc3d44ddeac8e6b3f7',
        '57cdc5d46ce4a595a9169b89ce82c29196dafde09690c8a1e937e61998ab7418',
        '67385ad3f3a8e2ae1575f6ef69c17fc6afb8f5a408cf825b3b6c7811651f9944',
        '6d6a55af0736ac218ba245e1eb683534696193d9a2713cd26c71f3a3ff3963f5',
        '64164be4e47bb3a55e2621fb58e4c0cbb586a971ff7796b23fdfc1b2c6974e9f',
        '5a45242d31b2f195047e766cb6078e59e3180a457c735155e754a805611f4b2c',
        'bb45da6c6ed1ecd20737f2ce795b41b3acbe84d10bbf81e694e211ec560fc006',
        'bab97e7baa2042f1daab8f42180bdd61b48fc5fad09489e776bb210afa97bcdc',
        '03c1cd22ba5e263fecd99760759d51e7a4a69e9884bc165125ea577d9e4bc33f',
        '4b46c21972949be0e7165853e0521d8ed3de9c78de2cf6c44fdbd960feb4df65',
        'b508660129f882d955f68c2d11abf0248ca87214e7730f834948f822f8ffa408',
        '754d4488766ed7c05bc7f6e1271b7651b1e4ab620a6420b7ee8421af83c9fce0',
        'b91b9bae5c9b44900859b98199bd21e22a0897c198f4cd7190a6f12adcb71d3a',
        '1cf93b60e665e9af3de2446929c11d41d2deda037abec97bb533c7590487f5bc',
        'a64828c5300407f0a4ac2339921f5d7c543a6a3e4d021520178377c337b5e07a',
        '9911751b8a6bf728cc8db64ae7d28438c501415adbb7fbf34e4293f3c7ef432d',
        '079597b0e4c19d9bf55a62a232cfa5b33c04c6a3063225f8512be5e80daca947',
        '1436a1a08b4b54bd9fb85ff322c351af5f31a5b0d7dcbde4759d7be1a5db7651',
        '91b3ccef0f56d5e9a2215093e3bbd09821e7b30d44a8fd9144c00a4814c83945',
        '0a15b1987ee0946c44130c999010ce3479c78fd4f9f6ef859fc39a581ec99905',
        'cf3eeb43a3bb8ed1ce82b2cff0ad98e7de518828ac9812894244a745df6632d5',
        '4f6d0705ffb403c2b6e02990007f81672c458fb223edb628623ff3a09bb6cf4f',
    },
    'hypr/material/system_settings.py': {
        '6ada14f0df0006302755de32245bde27c764909248e48a8546729f8558eea764',
        'ae9f6f20cce8b165ec2d272304a9264f434dd75641886c5f4dbb70049cb595c6',
        '5c32ad0cb5022ecc85fa3145aa0d0c862eddb06e03802c1f8bd53e3de810f2c3',
    },
    'hypr/material/settings_search.py': {
        '596ae7453a668c366f79453ae4d5e392e508100213619d9499837ea5c5900aca',
        '7a61cceb69d66a49def6d38722554477bdea49cdfb4c1062233c3c1da7249f03',
        '6b1a4dd973a2fc0bd956e08b6166c0b24c9bc765ef3c50ba614b62d119958365',
        '25b7cd083cbe2740a105f57927e6cf234c2c3640e5a3a5cb077c9adf1a24e22d',
        'f0f55429264994ea51f3b5570caf4f4198d0556c52924ab7f142c857ea45272a',
        '496b46a3198db5170d96b1c74ec4c117588f38a234c940081a40af766171da99',
        '9594c6a49d53cdc482aa621e4dc015069c3b304ab7e4b863d0da551fe6e61010',
        'f2099ca4c7311266afd6c1d451de45e6e34d8b1975a7b5330801783c346bcedd',
        '9d48518be86bd844674425cfa884dd7bbb9c3d8c0314abf53ebc70c93f8509ea',
        '937641faef9828b144193d1681e7f343b6f82b5e4ee3f91661f9a056fb4b1f32',
        '952416df7cbb467ab770bd0899abb013237f399d4ee00fd58e84757f577d812d',
        'aeeb3912bb62317ade902b600505459173e455cdc7029eb7457ad5cf5d63145a',
        '19714fd4fc5ed85d3c0fe3ec15050d67be21340a4cdf97ad3d10256c3ad63e25',
        '175f06c606726a8c1aac931f290c7edd2c03a218f1444601b080c7adf2aed924',
        'dbf34308a3eb862ab02d3bdc3391cf9b5f316400a2c745479f797622bd161327',
        '6310bf7366bde2bed6292364103ca8b0317583319f97c62fd044a08c9a34ea13',
        '394fbb6b0c5890cdaf3882afca0ef6ccb3f36d0efb878d6acfd618d619add366',
        '1ee02f91f8206647ee2c2f00cf60102a0fc275a9e8c99bc809234ffbd1ea7ebf',
        'ae5151a24a7f9f4b9a3125379755a79221b1e542473006d798ae5ef5e6577dce',
        '91a651354d48dd6d37567e6451f89974f0207d3c739dff980274e93364d796c5',
    },
    'waybar/gpu.frag': {
        'f99992a28093ca7b29ef7a2ad021ac3326a9040206b6bf585c8963dfcfc66faf',
        '6792055a226764950375a1f19ae7cb1ea2ad08ad487b3486daebe28d626316e3'},
    'waybar/cpu.frag': {
        '248df7602499ae1f3683c3f48ba5246b4d406b4c2858a50a9271da636f0ce9dd',
        '8efe53ced61c56e5fcf6c53353062aff3d4b970170a14927de52d4ab05fce4bc'},
    'waybar/mobo.frag': {
        '4751e542893f91c23a9f7c2305ec60bbbe10c47ff68fff8a3b3db85379c95bfb',
        'b8d2197f7d42195fa44706b25d8b703ff3b7c8827b1ab9992ce4f360975dba4c'},
    'waybar/ram.frag': {
        '693850a8536632d6b2b760ef5685fa2ea5367f01e21dcaec81786dbf188e4a67',
        '8c7cc9ee2778b4e65b149c8c05a12986c97a013b70a6e5e44588c5506c31740d',
        '142b3ccd9d33987c93cda708cb06476123d8c60acf617c957261cfa263fd7d2c'},
    'waybar/storage.frag': {
        '4fffc8e1a9854614633384c0bee423657aa727474c67f78a6ebd26a641df1785',
        '946c50555c0d8129ba31ed38ec1b8ed1acf43cd6d516b0af2c09fa3137e83073'},
}

def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    fd, temporary = tempfile.mkstemp(prefix='.material-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


WORKSPACE_FONTS = {'waybar/workspace-turn.ttf', 'fontconfig/conf.d/50-let-workspace-turn.conf'}


def reload_waybar(font_changed):
    # SIGUSR2 reloads the bar configuration, not GTK's process-wide font map.
    uid = str(os.getuid())
    if font_changed:
        # Only replace the stock instance started by hyprland.lua. Leave custom
        # command lines alone and do not start a bar if the user stopped it.
        lookup = ['pgrep', '-u', uid, '-fx', '(/usr/bin/)?waybar']
        pids = subprocess.run(lookup, capture_output=True, text=True, timeout=5).stdout.split()
        if len(pids) == 1:
            os.kill(int(pids[0]), signal.SIGTERM)
            for _ in range(40):
                current = subprocess.run(lookup, capture_output=True, text=True, timeout=5).stdout.split()
                if pids[0] not in current:
                    if not current:
                        subprocess.run(['hyprctl', 'eval', 'hl.exec_cmd("waybar")'],
                                       check=True, capture_output=True, timeout=5)
                    return
                time.sleep(.05)
        print('Restart custom Waybar instances to load the new workspace icons.')
    subprocess.run(['pkill', '-USR2', '-u', uid, '-x', 'waybar'], capture_output=True, timeout=5)


def process_ids(pattern):
    found = subprocess.run(['pgrep', '-u', str(os.getuid()), '-fx', pattern],
                           text=True, capture_output=True, timeout=5)
    if found.returncode not in (0, 1):
        raise RuntimeError('Could not inspect desktop services.')
    return {int(pid) for pid in found.stdout.split()}


def stop_processes(pattern):
    pids = process_ids(pattern)
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    # Wait for the old singletons to release their locks before config.reloaded.
    for _ in range(60):
        if not any(Path(f'/proc/{pid}').exists() for pid in pids):
            return
        time.sleep(.05)
    raise RuntimeError('Timed out stopping a desktop service.')


def workers(config, clipboard=False):
    commands = {name: r'(/usr/bin/)?python3 ' + re.escape(str(config / path)) for name, path in (
        ('wallpaper', 'hypr/material/wallpaper.py'), ('widgets', 'hypr/material/widgets.py'),
        ('quick_actions', 'hypr/material/quick_actions.py'),
        ('workspaces', 'waybar/workspaces.py'))}
    if clipboard:
        db = Path(os.getenv('XDG_CACHE_HOME', Path.home()/'.cache')) / 'minimal-hyprland/clipboard.db'
        for kind in ('text', 'image'):
            commands[f'{kind} clipboard'] = (f'(/usr/bin/)?wl-paste --type {kind} --watch cliphist '
                                            f'-db-path {re.escape(str(db))} -max-items 200 -min-store-length 1 store')
    return commands


def dock_pattern(config):
    return r'(/usr/bin/)?python3 ' + re.escape(str(config / 'hypr/material/dock.py'))


def reload_release(config, stock):
    """Strict counterpart of the best-effort CLI reload, including login-only services."""
    def run(*command):
        return subprocess.run(command, capture_output=True, text=True, timeout=10, check=True).stdout.strip()

    expected = workers(config, clipboard=True)
    dock_pat = dock_pattern(config)
    dock_was_running = bool(process_ids(dock_pat))
    stop_patterns = list(expected.values()) + ([dock_pat] if dock_was_running else [])
    stop_processes('|'.join(stop_patterns))
    run('hyprctl', 'reload')  # hyprland.lua restarts the singletons above.
    if dock_was_running:
        expected['dock'] = dock_pat
    errors = run('hyprctl', 'configerrors')
    if errors:
        raise RuntimeError('Hyprland: ' + errors)
    run('python3', str(config / 'hypr/material/settings.py'), '--install-launcher')
    run('makoctl', 'reload')
    run('systemctl', '--user', 'try-restart', 'hyprpolkitagent.service')
    for name in stock:
        pattern = '(/usr/bin/)?' + name
        stop_processes(pattern)
        run('hyprctl', 'eval', f'hl.exec_cmd("{name}")')
        expected[name] = pattern
    if 'waybar' not in stock:
        # A custom bar must retain its command line.
        reload_waybar(False)
    subprocess.run(['pkill', '-USR1', '-u', str(os.getuid()), '-x', 'kitty'], capture_output=True, timeout=5)
    deadline = time.monotonic() + 6
    while True:
        time.sleep(.2)
        missing = [name for name, pattern in expected.items() if not process_ids(pattern)]
        if not missing:
            return
        if time.monotonic() >= deadline:
            raise RuntimeError('Failed to restart: ' + ', '.join(missing))


def reload_session(config, font_changed=False):
    stop_processes('|'.join((*workers(config).values(), dock_pattern(config))))
    for command in (["hyprctl", "reload"], ["python3", str(config / "hypr/material/settings.py"), "--install-launcher"], ["makoctl", "reload"],
                    ["pkill", "-USR1", "-u", str(os.getuid()), "-x", "kitty"]):
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=10)
            if result.returncode:
                print('Reload manually if running:', ' '.join(command))
        except (OSError, subprocess.SubprocessError):
            print('Reload manually if running:', ' '.join(command))

    try:
        reload_waybar(font_changed)
    except (OSError, subprocess.SubprocessError):
        print('Restart Waybar manually to load the new workspace icons.')


def sddm_update_needed():
    check = subprocess.run(['/usr/bin/bash', str(ROOT/'install-sddm.sh'), '--check'],
                           capture_output=True, text=True, timeout=10)
    if check.returncode not in (0, 2):
        raise RuntimeError(check.stderr.strip() or 'Could not verify the SDDM theme.')
    return check.returncode == 2


def apply_sddm():
    # Only the theme installer runs as root. Never restart the display manager.
    result = subprocess.run(['pkexec', '--disable-internal-agent', '/usr/bin/bash', str(ROOT/'install-sddm.sh')],
                            capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
    if result.returncode in (126, 127):
        raise RuntimeError('SDDM authorization cancelled or denied.')
    if result.returncode:
        raise RuntimeError('SDDM: ' + (result.stderr.strip() or 'Theme installation failed.'))


def material_lock_change():
    # Only upgrade an existing Let build, never replace the system locker.
    binary = Path.home()/'.local/lib/homelet/hyprlock'
    if not binary.is_file() or not binary.with_name('lock-widgets-v1').is_file():
        return None
    if binary.is_symlink():
        raise RuntimeError('Refusing to replace a custom Hyprlock symlink.')
    with tempfile.TemporaryDirectory(prefix='let-lock-') as tmp:
        build = subprocess.run(['bash', str(ROOT/'tools/build-material-lock.sh')],
                               env=dict(os.environ, HOMELET_LOCK_DEST=tmp), capture_output=True, timeout=900)
        if build.returncode:
            raise RuntimeError('Could not build the updated Material Hyprlock. Check the build dependencies.')
        return ('native/hyprlock', binary, binary.read_bytes(), (Path(tmp)/'hyprlock').read_bytes())


def changes(config, state, tag=None):
    baseline = json.loads((ROOT / 'material-update.json').read_text())
    release = runpy.run_path(str(ROOT / 'config/hypr/material/dots_update.py'))
    record = (config / release['RECEIPT']).resolve()
    previous = record.read_bytes() if record.exists() else None
    prior = json.loads(previous) if previous else {}
    pristine = prior.get('files', {})
    installed = {}
    for receipt in state.glob('*/manifest.json'):
        for row in json.loads(receipt.read_text()):
            installed.setdefault(row['target'], set()).add(row['installed'])
    result = []
    for relative, original in baseline.items():
        source = ROOT / 'config' / relative
        target = (config / relative).resolve()
        old = target.read_bytes() if target.exists() else None
        old_hash = digest(old) if old is not None else None
        new = source.read_bytes()
        if relative == 'waybar/config.jsonc':
            # Add new stock modules once. Keep existing handlers, personalized
            # tooltips, module order and disabled modules in place.
            if old is None:
                raise RuntimeError(f'Missing {target}; install the dots with Let first.')
            current = json.loads(old)
            theme = json.loads(new)
            modules = current.get('group/workspaces', {}).get('modules')
            stock_slots = [f'custom/ws{i}' for i in range(1, 10)]
            if modules == stock_slots and 'custom/space' not in current and 'custom/ws10' not in current:
                modules.insert(0, 'custom/space')
                modules.append('custom/ws10')
            for key in ('custom/space', 'custom/ws10'):
                current.setdefault(key, theme[key])
            space = current.get('custom/space')
            stock_exec = theme['custom/space']['exec']
            if isinstance(space, dict) and space.get('exec') == stock_exec.replace('󰌨 1', '▤ 1'):
                space['exec'] = stock_exec
            for number in range(1, 10):
                key = f'custom/ws{number}'
                button = current.get(key)
                legacy_click = f"hyprctl dispatch 'hl.dsp.focus({{ workspace = {number} }})'"
                if isinstance(button, dict) and button.get('on-click') == legacy_click:
                    button['on-click'] = theme[key]['on-click']
                if isinstance(button, dict) and button.get('on-click') == theme[key]['on-click']:
                    old_button = dict(theme[key], tooltip=False)
                    old_button.pop('on-click-right')
                    if button == old_button:
                        button['tooltip'] = True
                    button.setdefault('on-click-right', theme[key]['on-click-right'])
            bell = current.get('custom/notifications', {})
            stock = theme['custom/notifications']
            if bell.get('on-click') == stock['on-click-right']:
                bell['on-click'] = stock['on-click']
                bell.setdefault('on-click-right', stock['on-click-right'])
            if current.get('position', 'top') == 'top':
                for key in ('height', 'spacing', 'margin-top', 'margin-left', 'margin-right'):
                    current[key] = theme[key]
            for key in ('cpu', 'memory', 'backlight', 'hyprland/language', 'custom/weather', 'custom/media-title', 'battery'):
                if key in current and 'on-click' not in current[key]:
                    current[key]['on-click'] = theme[key]['on-click']
            # Migrate only the stock 30-minute poll, not custom commands or intervals.
            weather = current.get('custom/weather', {})
            stock = theme['custom/weather']
            if (weather.get('exec') == stock['exec'].removesuffix(' --watch')
                    and weather.get('interval') == 1800):
                del weather['interval']
                weather['exec'] = stock['exec']
                for key in ('restart-interval', 'exec-on-event'):
                    weather.setdefault(key, stock[key])
            if 'group/media' not in current:
                for key in ('group/media','custom/media-title','custom/media-control'):
                    current.setdefault(key,theme[key])
                legacy=current.get('custom/equalizer',{})
                # Migrate only the stock sampler; retain custom scripts and hidden choices.
                if legacy.get('exec') == theme.get('custom/equalizer',{}).get('exec'):
                    for section in ('modules-left','modules-center','modules-right'):
                        if isinstance(current.get(section),list):
                            current[section]=list(dict.fromkeys('group/media' if item=='custom/equalizer' else item for item in current[section]))
            # Waybar terminates the click process group on reload. Detach only the stock launcher.
            settings = current.get('custom/settings')
            old_click = 'python3 "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/settings.py"'
            if 'custom/settings' not in current:
                current['custom/settings'] = theme['custom/settings']
                left = current.get('modules-left')
                if isinstance(left,list) and 'custom/settings' not in left:
                    left.insert(left.index('custom/power')+1 if 'custom/power' in left else 0,'custom/settings')
            elif isinstance(settings, dict) and settings.get('on-click') == old_click:
                settings['on-click'] = theme['custom/settings']['on-click']
            mic = 'pulseaudio#microphone'
            if mic not in current:
                current[mic] = theme[mic]
                sections = [current.get(key, []) for key in ('modules-left', 'modules-center', 'modules-right')]
                if not any(mic in items for items in sections):
                    items = next((items for items in sections if 'pulseaudio' in items), current.setdefault('modules-right', []))
                    items.insert(items.index('pulseaudio') if 'pulseaudio' in items else len(items), mic)
            mic_ind = 'custom/mic-indicator'
            if mic_ind not in current:
                current[mic_ind] = theme[mic_ind]
                sections = [current.get(key, []) for key in ('modules-left', 'modules-center', 'modules-right')]
                if not any(mic_ind in items for items in sections):
                    items = next((items for items in sections if mic in items),
                                 next((items for items in sections if 'pulseaudio' in items), current.setdefault('modules-right', [])))
                    anchor = items.index(mic) if mic in items else (items.index('pulseaudio') if 'pulseaudio' in items else len(items))
                    items.insert(anchor, mic_ind)
            wireless = 'custom/wireless-battery'
            if wireless not in current:
                current[wireless] = theme[wireless]
                right = current.setdefault('modules-right', [])
                if not any(wireless in current.get(section, []) for section in ('modules-left', 'modules-center', 'modules-right')):
                    right.insert(right.index('bluetooth') + 1 if 'bluetooth' in right else len(right), wireless)
            elif isinstance(current[wireless], dict) and current[wireless].get('on-click') == theme['bluetooth']['on-click']:
                current[wireless]['on-click'] = theme[wireless]['on-click']
            if 'custom/recording' not in current:
                current['custom/recording'] = theme['custom/recording']
                right = current.setdefault('modules-right', [])
                if 'custom/recording' not in right:
                    right.insert(right.index('custom/notifications') if 'custom/notifications' in right else len(right), 'custom/recording')
            if 'custom/activity' not in current:
                current['custom/activity'] = theme['custom/activity']
                right = current.setdefault('modules-right', [])
                if 'custom/activity' not in right:
                    right.insert(right.index('custom/github')+1 if 'custom/github' in right else 0, 'custom/activity')
            elif isinstance(current['custom/activity'], dict) and current['custom/activity'].get('format') in ('', '') and 'exec' not in current['custom/activity']:
                current['custom/activity'].update({k: v for k, v in theme['custom/activity'].items() if k != 'on-click'})
                current['custom/activity'].pop('tooltip-format', None)
            if isinstance(current.get('custom/github'), dict) and current['custom/github'].get('format') == '' and 'exec' not in current['custom/github']:
                current['custom/github'].update({k: v for k, v in theme['custom/github'].items() if k != 'on-click'})
                current['custom/github'].pop('tooltip-format', None)
            if 'custom/keys' not in current:
                current['custom/keys'] = theme['custom/keys']
                right = current.setdefault('modules-right', [])
                if 'custom/keys' not in right:
                    right.insert(right.index('custom/activity')+1 if 'custom/activity' in right else 0, 'custom/keys')
            motion = runpy.run_path(str(ROOT/'tools/waybar_motion.py'))
            built = motion['build'](config/'waybar', current)
            if built:
                library, binary = built
                result.append(('waybar/'+library.name, library, None, binary))
            if 'custom/vpn' not in current:
                current['custom/vpn'] = theme['custom/vpn']
                right = current.get('modules-right')
                if isinstance(right, list) and 'custom/vpn' not in right:
                    index = right.index('network') if 'network' in right else len(right)
                    right.insert(index, 'custom/vpn')
            for key in ('clock#date', 'clock#time'):
                if key in current:
                    current[key]['format'] = current[key].get('format', '').removesuffix(' |')
            if current.get('position') in ('left', 'right'):
                backend = runpy.run_path(str(ROOT / 'config/hypr/material/settings_backend.py'))
                backend['position_bar'](current, current['position'])
            new = (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode()
        elif relative == 'mako/config' and old is not None:
            text = old.decode()
            global_config = text.split('[',1)[0]
            new = old if re.search(r'(?m)^\s*max-history\s*=',global_config) else b'max-history=30\n'+old
            if not re.search(r'(?m)^\s*\[mode=let-focus\]', text):
                new += b'\n' + source.read_bytes().split(b'\n\n')[-1]
        elif relative in ('waybar/colors.css', 'hypr/material/colors.lua') and old is not None:
            new = old  # User-selected palette survives visual updates.
        elif relative in ('hypr/config/keybinds.lua', 'hypr/hypridle.conf') and old is not None:
            # Merge only known stock commands into personalized bindings/timers.
            invocation = 'bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/material/lock.sh"'
            if relative.endswith('.lua'):
                invocation = invocation.replace('"', chr(92) + '"')
            new = old.replace(b'pidof hyprlock || hyprlock', ('pidof hyprlock || ' + invocation).encode())
            if relative.endswith('.lua') and b'require("material/spaces")' not in new:
                # Upgrade only the original gestures and actions. Leave custom
                # combinations in place, including disabled stock shortcuts.
                stock = source.read_bytes()
                gestures = stock[stock.index(b'hl.gesture('):stock.index(b'hl.bind(')]
                new = b'require("material/spaces")\n' + new.replace(
                    b'hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })\n', gestures)
                for modifiers, old_action, action in (
                    (b' + ', b'hl.dsp.focus({ workspace = i })', b'homelet_workspace("slot", i)'),
                    (b' + SHIFT + ', b'hl.dsp.window.move({ workspace = i })', b'homelet_workspace("slot", i, true)'),
                ):
                    prefix = b'hl.bind(mainMod .. "' + modifiers + b'" .. i % 10, '
                    new = new.replace(prefix + old_action + b')', prefix + action + b')')
        elif (old != new and old_hash != original
              and not (old is not None and old_hash == pristine.get(relative))
              and old_hash not in installed.get(str(target), set())
              and old_hash not in LEGACY.get(relative, set())):
            raise RuntimeError(f'Local changes in {target}; merge that file before applying. Nothing written.')
        if old != new:
            result.append((relative, target, old, new))
    receipt = release['source_receipt'](ROOT, tag)
    if tag and prior.get('lock_patch') != json.loads(receipt)['lock_patch']:
        native = material_lock_change()
        if native:
            result.append(native)
    if previous != receipt:
        result.append((release['RECEIPT'], record, previous, receipt))
    return result


def restore(backup, check=False):
    manifest = json.loads((backup / 'manifest.json').read_text())
    for row in manifest:
        target = Path(row['target'])
        if not target.is_file() or digest(target.read_bytes()) != row['installed']:
            raise RuntimeError(f'Changed since apply: {target}; restore manually to preserve newer edits.')
        if row['existed'] and not (backup / row['relative']).is_file():
            raise RuntimeError('Incomplete backup; nothing restored.')
    if not check:
        for row in reversed(manifest):
            target = Path(row['target'])
            if row['existed']:
                write(target, (backup / row['relative']).read_bytes())
            else:
                target.unlink()
    print('Backup checked.' if check else f'Restored {backup}')
    return manifest


def guard_editor():
    if not os.getenv('HYPRLAND_INSTANCE_SIGNATURE'):return
    result = subprocess.run(['hyprctl','layers','-j'], capture_output=True, text=True, timeout=5, check=True)
    def contains_editor(value):
        if isinstance(value, dict):
            return value.get('namespace') == 'homelet-widget-editor' or any(contains_editor(v) for v in value.values())
        if isinstance(value, list):return any(contains_editor(v) for v in value)
        return False
    if contains_editor(json.loads(result.stdout)):
        raise RuntimeError('Save or cancel the open widget editor before applying; nothing written.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check', action='store_true')
    p.add_argument('--no-reload', action='store_true')
    p.add_argument('--config-dir', type=Path, default=Path(os.getenv('XDG_CONFIG_HOME', Path.home()/'.config')))
    p.add_argument('--state-dir', type=Path, default=Path(os.getenv('XDG_STATE_HOME', Path.home()/'.local/state'))/'homelet/material-backups')
    p.add_argument('--restore', type=Path)
    p.add_argument('--release', help='Apply this GitHub tag and verify the live desktop')
    p.add_argument('--sddm', action='store_true', help='Include the Let SDDM theme in a release update')
    args = p.parse_args()
    if args.sddm and not args.release:
        p.error('--sddm requires --release')
    if args.release:
        if args.restore or args.no_reload or args.check or not os.getenv('HYPRLAND_INSTANCE_SIGNATURE'):
            p.error('Release updates require a running Hyprland session.')
        update_sddm = args.sddm and sddm_update_needed()
        stock = [name for name in ('waybar', 'hypridle') if len(process_ids('(/usr/bin/)?' + name)) == 1]
    if args.restore:
        manifest = restore(args.restore, args.check)
    else:
        updates = changes(args.config_dir, args.state_dir, args.release)
        for relative, *_ in updates:
            print('Update', relative)
        if args.check:
            print(f'{len(updates)} files ready; personal settings and monitor scale preserved.')
            return
        if not updates:
            print('Already applied.')
            return
        if not args.no_reload:guard_editor()
        args.state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        backup = Path(tempfile.mkdtemp(prefix=datetime.now().strftime('%Y%m%d-%H%M%S-'), dir=args.state_dir))
        manifest = []
        for relative, target, old, new in updates:
            if old is not None:
                saved = backup / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                saved.write_bytes(old)
            manifest.append(dict(relative=relative, target=str(target), existed=old is not None, installed=digest(new)))
        (backup / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        applied = []
        try:
            for relative, target, old, new in updates:
                write(target, new)
                applied.append((target, old))
        except Exception:
            for target, old in reversed(applied):
                if old is None:
                    target.unlink(missing_ok=True)
                else:
                    write(target, old)
            raise
        print(f'Backup: {backup}')
    if args.release:
        try:
            reload_release(args.config_dir, stock)
            if update_sddm:
                apply_sddm()  # Last step: a failed user-session reload never touches SDDM.
        except Exception as error:
            try:
                restore(backup)
                reload_release(args.config_dir, stock)
            except Exception as rollback:
                raise RuntimeError(f'{error}. Recovery incomplete: {rollback}. Backup: {backup}') from error
            raise RuntimeError(f'{error}. Restored the previous release.') from error
    elif not args.check and not args.no_reload:
        reload_session(args.config_dir, any(row['relative'] in WORKSPACE_FONTS for row in manifest))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from None
