"""Knowledge & culture portal content: WMO phenomena encyclopedia, the Emirati
«درور» calendar counted from the rising of Suhail, live links between each
phenomenon and the current forecast, and a daily quiz.

Pure functions (no Streamlit).
"""

from __future__ import annotations

import random
from datetime import date
from typing import Dict, List, Optional, Tuple

import re

import pandas as pd

from culture_content import RICH

# (code, title_ar, title_en, body_ar, body_en) — body: what it is. where it appears here. what we observe.
PHENOMENA: List[Tuple[str, str, str, str, str]] = [('CLOUD',
  'قاعدة السحاب',
  'Cloud base',
  'قاعدة السحاب هي ارتفاع أدنى طبقة سحابية فوق سطح الأرض. كلما انخفضت القاعدة زادت الرطوبة النسبية قرب السطح. في '
  'الإمارات تظهر قواعد منخفضة غالباً مع الرطوبة القادمة من بحر عمان على الجبال الشرقية.',
  'Cloud base is the height of the lowest cloud layer above the surface. A lower base means higher relative humidity '
  'near the ground. In the UAE low bases often appear when moisture arrives from the Gulf of Oman over the eastern '
  'mountains.'),
 ('FOG',
  'الضباب',
  'Fog',
  'الضباب ظاهرة مائية رسمية (Hydrometeor) تتكون من قطرات ماء دقيقة معلقة في الهواء تخفض الرؤية إلى أقل من كيلومتر '
  'واحد. يحدث غالباً بالإشعاع الليلي أو بالرطوبة القادمة من البحر. نلاحظه بتدني الرؤية على الطرق الساحلية والداخلية '
  'فجراً.',
  'Fog is an official hydrometeor made of tiny water droplets suspended in the air that reduce visibility to less than '
  'one kilometre. It often forms by night-time radiation cooling or by moisture arriving from the sea. We notice it by '
  'reduced visibility on coastal and inland roads at dawn.'),
 ('RAIN',
  'المطر',
  'Rain',
  'المطر هطول مائي (Hydrometeor) يتكون من قطرات ماء قطرها أكبر من 0.5 مم تسقط من السحب وتصل إلى الأرض. في الإمارات '
  'يرتبط غالباً بالسحب الركامية فوق الجبال الشرقية. نلاحظه بتساقط قطرات واضحة على الأرض.',
  'Rain is a hydrometeor consisting of water drops larger than 0.5 mm that fall from clouds and reach the ground. In '
  'the UAE it is often linked to cumuliform clouds over the eastern mountains. We notice it by clear drops reaching '
  'the ground.'),
 ('HAIL',
  'البرد',
  'Hail',
  'البرد هطول صلب يتكون من كرات جليد تسقط من السحب الركامية القوية. يحدث عندما يرتفع الماء فوق مستوى التجمد داخل تيار '
  'صاعد قوي ثم يسقط. نلاحظه بقطرات جليد صلبة على الأرض.',
  'Hail is solid precipitation of ice balls falling from strong cumulonimbus clouds. It forms when water is carried '
  'above the freezing level inside a strong updraft and then falls. We notice it by hard ice pellets on the ground.'),
 ('DUST',
  'العاصفة الغبارية',
  'Dust storm',
  'العاصفة الغبارية ظاهرة ليثومترية (Lithometeor) ترتفع فيها جزيئات الغبار من سطح الأرض بفعل الرياح القوية وتخفض '
  'الرؤية بشكل كبير. شائعة مع رياح الشمال النشطة. نلاحظها بجدار غبار يتحرك مع الرياح.',
  'A dust storm is a lithometeor in which strong winds lift dust particles from the ground and greatly reduce '
  'visibility. Common with active shamal winds. We notice it by a moving wall of dust.'),
 ('THUNDER',
  'الرعد والبرق',
  'Thunder and lightning',
  'الرعد والبرق ظواهر كهربائية (Electrometeors) تنتج عن التفريغ الكهربائي داخل السحب الركامية أو بينها وبين الأرض. '
  'البرق هو الضوء، والرعد هو الصوت الناتج عن تمدد الهواء السريع. تظهر غالباً مع الخلايا الركامية فوق الجبال الشرقية.',
  'Thunder and lightning are electrometeors produced by electrical discharges inside cumulonimbus clouds or between '
  'cloud and ground. Lightning is the light, thunder is the sound of rapid air expansion. They usually appear with '
  'cumuliform cells over the eastern mountains.'),
 ('DRIZZLE',
  'الرذاذ',
  'Drizzle',
  'الرذاذ هطول خفيف من قطرات ماء صغيرة جداً (أقل من 0.5 مم) تسقط ببطء من السحب المنخفضة. غالباً لا يبلل الأرض بشكل '
  'كبير. في الإمارات يظهر أحياناً مع السحب الطبقية الرقيقة.',
  'Drizzle is light precipitation of very small water droplets (less than 0.5 mm) falling slowly from low clouds. It '
  'often does not wet the ground much. In the UAE it sometimes appears with thin stratus clouds.'),
 ('MIST',
  'الشبورة',
  'Mist',
  'الشبورة ظاهرة مائية تقلل الرؤية لكنها تبقى أفضل من الضباب (عادة بين 1 و 5 كم). تتكون من قطرات ماء دقيقة جداً. شائعة '
  'فجراً على السواحل.',
  'Mist is a hydrometeor that reduces visibility but keeps it better than fog (usually between 1 and 5 km). It '
  'consists of very fine water droplets. Common at dawn along coasts.'),
 ('SANDSTORM',
  'العاصفة الرملية',
  'Sandstorm',
  'العاصفة الرملية ترفع الرمال من سطح الأرض بفعل الرياح القوية، وغالباً تكون أكثر خشونة من الغبار. شائعة في المناطق '
  'الصحراوية المفتوحة مع رياح الشمال.',
  'A sandstorm lifts sand from the ground by strong winds and is often coarser than dust. Common in open desert areas '
  'with shamal winds.'),
 ('VIRGA',
  'فيرغا',
  'Virga',
  'الفيرغا هطول يسقط من السحابة لكنه يتبخر قبل أن يصل إلى الأرض. يظهر كخطوط تحت السحابة. شائع في الأجواء الجافة فوق '
  'الإمارات.',
  'Virga is precipitation that falls from a cloud but evaporates before reaching the ground. It appears as streaks '
  'under the cloud. Common in dry air over the UAE.'),
 ('DEW',
  'الندى',
  'Dew',
  'الندى قطرات ماء تتكثف على الأسطح الباردة ليلاً عندما تصل الرطوبة إلى نقطة الندى. شائع فجراً على النباتات والسيارات '
  'في الإمارات.',
  'Dew is water droplets that condense on cold surfaces at night when humidity reaches the dew point. Common at dawn '
  'on plants and cars in the UAE.'),
 ('FROST',
  'الصقيع',
  'Frost',
  'الصقيع طبقة جليد رقيقة تتشكل على الأسطح عندما تنخفض الحرارة تحت الصفر مع رطوبة كافية. نادر في الإمارات إلا على قمم '
  'الجبال المرتفعة شتاءً.',
  'Frost is a thin layer of ice that forms on surfaces when temperature falls below zero with sufficient moisture. '
  'Rare in the UAE except on high mountain peaks in winter.'),
 ('HAZE',
  'الضباب الدخاني الخفيف',
  'Haze',
  'الضباب الدخاني الخفيف (Haze) جزيئات جافة دقيقة معلقة في الهواء تقلل الرؤية وتعطي الأفق مظهراً باهتاً. قد يكون '
  'غباراً أو ملوثاً.',
  'Haze consists of very fine dry particles suspended in the air that reduce visibility and give the horizon a pale '
  'appearance. It may be dust or pollution.'),
 ('SMOKE',
  'الدخان',
  'Smoke',
  'الدخان جزيئات ناتجة عن الاحتراق معلقة في الهواء. في الإمارات قد يظهر من حرائق بعيدة أو نشاط صناعي ويقلل الرؤية.',
  'Smoke consists of particles from combustion suspended in the air. In the UAE it may come from distant fires or '
  'industrial activity and reduce visibility.'),
 ('SQUALL',
  'الزوبعة',
  'Squall',
  'الزوبعة زيادة مفاجئة في سرعة الرياح تستمر لدقيقة على الأقل وتتجاوز 25 عقدة. غالباً تصاحب العواصف الرعدية.',
  'A squall is a sudden increase in wind speed lasting at least one minute and exceeding 25 knots. Often accompanies '
  'thunderstorms.'),
 ('WATERSPOUT',
  'عمود الماء',
  'Waterspout',
  'عمود الماء إعصار قمعي يتشكل فوق سطح البحر. قد يظهر في الخليج العربي أو بحر عمان مع عدم استقرار قوي.',
  'A waterspout is a tornado that forms over water. It may appear in the Arabian Gulf or Gulf of Oman with strong '
  'instability.'),
 ('LIGHTNING',
  'البرق',
  'Lightning',
  'البرق تفريغ كهربائي مرئي داخل السحابة أو بينها وبين الأرض. يظهر كوميض ضوء قوي قبل سماع الرعد.',
  'Lightning is a visible electrical discharge inside a cloud or between cloud and ground. It appears as a bright '
  'flash before thunder is heard.'),
 ('RAINBOW',
  'قوس قزح',
  'Rainbow',
  'قوس قزح ظاهرة بصرية تنتج عن انكسار وانعكاس ضوء الشمس في قطرات المطر. يظهر عندما تكون الشمس خلف الراصد والمطر أمامه.',
  'A rainbow is an optical phenomenon produced by refraction and reflection of sunlight in raindrops. It appears when '
  'the sun is behind the observer and rain is ahead.'),
 ('HALO',
  'الهالة',
  'Halo',
  'الهالة حلقة مضيئة حول الشمس أو القمر تنتج عن انكسار الضوء في بلورات الجليد في السحب العالية. شائعة مع السحب '
  'الرقيقة.',
  'A halo is a bright ring around the sun or moon produced by refraction of light in ice crystals in high clouds. '
  'Common with thin cirrus clouds.'),
 ('MIRAGE',
  'السراب',
  'Mirage',
  'السراب ظاهرة بصرية تنتج عن انكسار الضوء في طبقات هواء مختلفة الحرارة. شائع في الصحراء الحارة ويظهر كبركة ماء وهمية.',
  'A mirage is an optical phenomenon produced by refraction of light in air layers of different temperatures. Common '
  'in hot deserts and appears as a false pool of water.'),
 ('DIAMOND_DUST',
  'غبار الماس',
  'Diamond dust',
  'غبار الماس بلورات جليد دقيقة جداً معلقة في الهواء في درجات حرارة منخفضة جداً. نادر في الإمارات.',
  'Diamond dust is very fine ice crystals suspended in the air at very low temperatures. Rare in the UAE.'),
 ('SPRAY',
  'الرذاذ البحري',
  'Spray',
  'الرذاذ البحري قطرات ماء ترفعها الرياح من سطح البحر. شائع مع الرياح النشطة على السواحل.',
  'Spray is water droplets lifted by wind from the sea surface. Common with active winds along coasts.'),
 ('DRIFTING_DUST',
  'الغبار المنجرف',
  'Drifting dust',
  'الغبار المنجرف غبار يتحرك أفقياً قرب سطح الأرض بفعل الرياح دون أن يرتفع عالياً. شائع في الصحراء مع رياح معتدلة.',
  'Drifting dust is dust moving horizontally near the ground by wind without rising high. Common in the desert with '
  'moderate winds.'),
 ('BLOWING_SAND',
  'الرمال المنجرفة',
  'Blowing sand',
  'الرمال المنجرفة رمال تتحرك بفعل الرياح على ارتفاع منخفض فوق سطح الأرض. شائعة في الكثبان الرملية.',
  'Blowing sand is sand moved by wind at low height above the ground. Common in sand dunes.'),
 ('DUST_DEVIL',
  'دوامة الغبار',
  'Dust devil',
  'دوامة الغبار عمود هوائي دوار صغير يرفع الغبار من سطح الأرض في الأيام الحارة الهادئة. شائعة في الصحراء.',
  'A dust devil is a small rotating column of air that lifts dust from the ground on hot calm days. Common in the '
  'desert.'),
 ('CONTRAIL',
  'مسار الطائرة',
  'Contrail',
  'مسار الطائرة خط أبيض من بلورات الجليد يتشكل خلف الطائرات في الأجواء الباردة الرطبة. شائع في السماء فوق الإمارات.',
  'A contrail is a white line of ice crystals that forms behind aircraft in cold moist air. Common in the sky over the '
  'UAE.'),
 ('CREPUSCULAR_RAYS',
  'أشعة الشفق',
  'Crepuscular rays',
  'أشعة الشفق أشعة ضوء الشمس التي تظهر بين السحب أو من خلف الجبال عند الشروق أو الغروب. ظاهرة بصرية جميلة.',
  'Crepuscular rays are beams of sunlight that appear between clouds or from behind mountains at sunrise or sunset. A '
  'beautiful optical phenomenon.'),
 ('GREEN_FLASH',
  'الوميض الأخضر',
  'Green flash',
  'الوميض الأخضر ظاهرة بصرية نادرة تظهر كلمع أخضر عند غروب الشمس أو شروقها فوق الأفق. يمكن رؤيتها في أجواء صافية.',
  'The green flash is a rare optical phenomenon that appears as a green gleam at sunset or sunrise above the horizon. '
  'Visible in clear air.'),
 ('SUN_PILLAR',
  'عمود الشمس',
  'Sun pillar',
  'عمود الشمس عمود ضوء عمودي فوق الشمس أو القمر ينتج عن انعكاس الضوء في بلورات الجليد. شائع مع السحب الرقيقة.',
  'A sun pillar is a vertical column of light above the sun or moon produced by reflection of light in ice crystals. '
  'Common with thin clouds.'),
 ('CORONA',
  'الإكليل',
  'Corona',
  'الإكليل حلقات ملونة حول الشمس أو القمر تنتج عن حيود الضوء في قطرات الماء أو بلورات الجليد الصغيرة. أصغر من الهالة.',
  'A corona is colored rings around the sun or moon produced by diffraction of light in small water droplets or ice '
  'crystals. Smaller than a halo.'),
 ('IRIDESCENCE',
  'التقزح',
  'Iridescence',
  'التقزح ألوان قزحية تظهر على حواف السحب الرقيقة بسبب حيود الضوء. ظاهرة بصرية جميلة.',
  'Iridescence is rainbow colors that appear on the edges of thin clouds due to light diffraction. A beautiful optical '
  'phenomenon.'),
 ('GLORY',
  'المجد',
  'Glory',
  'المجد حلقات ملونة تظهر حول ظل الراصد على السحب أو الضباب عندما تكون الشمس خلفه. ظاهرة نادرة.',
  "A glory is colored rings that appear around the observer's shadow on clouds or fog when the sun is behind them. A "
  'rare phenomenon.'),
 ('TWILIGHT_COLOURS',
  'ألوان الشفق',
  'Twilight colours',
  'ألوان الشفق الألوان الجميلة في السماء عند الشروق أو الغروب بسبب تشتت الضوء في الغلاف الجوي. شائعة في الإمارات.',
  'Twilight colours are the beautiful colors in the sky at sunrise or sunset due to light scattering in the '
  'atmosphere. Common in the UAE.'),
 ('FOEHN',
  'رياح الفوهن',
  'Foehn wind',
  'رياح الفوهن رياح دافئة جافة تهبط من الجبال بعد أن تفقد رطوبتها. في الإمارات قد تظهر على الجانب الغربي لجبال الحجر.',
  'Foehn wind is a warm dry wind that descends from mountains after losing its moisture. In the UAE it may appear on '
  'the western side of the Hajar Mountains.'),
 ('KATABATIC',
  'الرياح المنحدرة',
  'Katabatic wind',
  'الرياح المنحدرة رياح باردة تهبط من المرتفعات ليلاً بسبب التبريد الإشعاعي. شائعة في المناطق الجبلية.',
  'Katabatic wind is a cold wind that descends from high ground at night due to radiative cooling. Common in '
  'mountainous areas.'),
 ('ANABATIC',
  'الرياح الصاعدة',
  'Anabatic wind',
  'الرياح الصاعدة رياح تصعد على سفوح الجبال نهاراً بسبب تسخين السطح. شائعة على جبال الحجر.',
  'Anabatic wind is a wind that rises up mountain slopes during the day due to surface heating. Common on the Hajar '
  'Mountains.'),
 ('SEA_BREEZE',
  'نسيم البحر',
  'Sea breeze',
  'نسيم البحر رياح تهب من البحر إلى اليابسة نهاراً بسبب اختلاف التسخين. شائع على سواحل الإمارات.',
  'Sea breeze is wind that blows from the sea to the land during the day due to differential heating. Common on UAE '
  'coasts.'),
 ('LAND_BREEZE',
  'نسيم البر',
  'Land breeze',
  'نسيم البر رياح تهب من اليابسة إلى البحر ليلاً بسبب تبريد اليابسة أسرع من البحر. شائع على السواحل.',
  'Land breeze is wind that blows from the land to the sea at night because land cools faster than the sea. Common on '
  'coasts.'),
 ('MONSOON',
  'المونسون',
  'Monsoon',
  'المونسون رياح موسمية تهب من المحيط الهندي نحو شبه الجزيرة العربية صيفاً. تؤثر على رطوبة الساحل الشرقي للإمارات.',
  'Monsoon is a seasonal wind that blows from the Indian Ocean toward the Arabian Peninsula in summer. It affects '
  "humidity on the UAE's eastern coast."),
 ('SHAMAL',
  'رياح الشمال',
  'Shamal',
  'رياح الشمال رياح شمالية غربية جافة ونشطة تهب على الخليج العربي. تثير الغبار وتزيد ارتفاع الموج في الخليج.',
  'Shamal is a dry and active northwesterly wind that blows over the Arabian Gulf. It raises dust and increases wave '
  'height in the Arabian Gulf.'),
 ('KOUS',
  'الكوس',
  'Al-Kous',
  'الكوس رياح جنوبية شرقية رطبة تهب على الساحل الشرقي للإمارات من بحر عمان. تزيد الرطوبة وقد تساعد على تكون السحب.',
  "Al-Kous is a humid southeasterly wind that blows on the UAE's eastern coast from the Gulf of Oman. It increases "
  'humidity and may help cloud formation.'),
 ('HABOOB',
  'الهبوب',
  'Haboob',
  'الهبوب جدار غبار كثيف يتحرك مع رياح قوية، غالباً مع العواصف الرعدية. شائع في المناطق الصحراوية.',
  'A haboob is a dense wall of dust that moves with strong winds, often with thunderstorms. Common in desert regions.'),
 ('MICROBURST',
  'الانفجار الدقيق',
  'Microburst',
  'الانفجار الدقيق ظاهرة هيدرومتيورية خطيرة تتكون من تيار هابط قوي ينزل من قاعدة السحابة الرعدية ويضرب سطح الأرض ثم '
  'ينتشر أفقياً في كل الاتجاهات. يحدث عادة مع الخلايا الركامية القوية. يظهر في الإمارات نادراً مع العواصف الرعدية فوق '
  'المناطق الداخلية والجبلية. نلاحظه برياح مفاجئة قوية جداً وارتفاع الغبار أو هطول كثيف مفاجئ ثم هدوء سريع.',
  'A microburst is a dangerous hydrometeor consisting of a strong downdraft that descends from the base of a '
  'thunderstorm cloud, hits the ground, and spreads horizontally in all directions. It usually occurs with strong '
  'cumuliform cells. In the UAE it is rare and appears with thunderstorms over inland and mountainous areas. We notice '
  'it by sudden very strong winds, dust lifting, or intense rain followed by rapid calming.'),
 ('GUST_FRONT',
  'جبهة الهبات',
  'Gust front',
  'جبهة الهبات الحد الأمامي للرياح الباردة الخارجة من العاصفة الرعدية. غالباً تسبق العاصفة وترفع الغبار.',
  'A gust front is the leading edge of cold air outflow from a thunderstorm. It often precedes the storm and raises '
  'dust.'),
 ('SHELF_CLOUD',
  'سحابة الرف',
  'Shelf cloud',
  'سحابة الرف سحابة أفقية طويلة على مقدمة العاصفة الرعدية. تشير إلى وصول جبهة الهبات.',
  'A shelf cloud is a long horizontal cloud on the leading edge of a thunderstorm. It indicates the arrival of a gust '
  'front.'),
 ('WALL_CLOUD',
  'سحابة الجدار',
  'Wall cloud',
  'سحابة الجدار انخفاض محلي في قاعدة السحابة الرعدية. قد تشير إلى إمكانية تكون إعصار قمعي.',
  'A wall cloud is a local lowering of the thunderstorm cloud base. It may indicate the possibility of a tornado.'),
 ('ANVIL',
  'سحابة السندان',
  'Anvil cloud',
  'سحابة السندان الجزء العلوي المسطح من السحابة الرعدية الذي يمتد أفقياً بسبب الرياح العلوية. علامة على عاصفة قوية.',
  'An anvil cloud is the flat upper part of a thunderstorm that spreads horizontally due to upper-level winds. A sign '
  'of a strong storm.'),
 ('MAMMATUS',
  'السحب الحلمية',
  'Mammatus',
  'السحب الحلمية أكياس متدلية من قاعدة السحابة، غالباً تحت سندان العاصفة. ظاهرة مثيرة للإعجاب.',
  'Mammatus are pouch-like clouds hanging from the cloud base, often under a storm anvil. An impressive phenomenon.'),
 ('FUNNEL_CLOUD',
  'السحابة القمعية',
  'Funnel cloud',
  'السحابة القمعية عمود هوائي دوار لا يلامس الأرض. قد تتطور إلى إعصار قمعي إذا لامست السطح.',
  'A funnel cloud is a rotating column of air that does not touch the ground. It may develop into a tornado if it '
  'reaches the surface.')]

IMAGES: Dict[str, str] = {'CLOUD': 'O3ydi.jpg',
 'FOG': 'BZVRB.jpg',
 'RAIN': 'rain.jpg',
 'HAIL': 'hail.jpg',
 'DUST': 'dust.jpg',
 'THUNDER': 'thunder.jpg',
 'DRIZZLE': 'drizzle.jpg',
 'MIST': 'mist.jpg',
 'SANDSTORM': 'sandstorm.jpg',
 'VIRGA': 'virga.jpg',
 'DEW': 'dew.jpg',
 'FROST': 'frost.jpg',
 'HAZE': 'haze.jpg',
 'RAINBOW': 'rainbow.jpg',
 'HALO': 'halo.jpg',
 'MIRAGE': 'mirage.jpg',
 'DUST_DEVIL': 'dust_devil.jpg',
 'MAMMATUS': 'mammatus.jpg',
 'ANVIL': 'anvil.jpg',
 'CREPUSCULAR_RAYS': 'crepuscular.jpg',
 'SEA_BREEZE': 'sea_breeze.jpg',
 'HABOOB': 'haboob.jpg',
 'SHAMAL': 'shamal.jpg',
 'CONTRAIL': 'contrail.jpg',
 'FUNNEL_CLOUD': 'funnel.jpg',
 'KOUS': 'kous.jpg',
 'LAND_BREEZE': 'land_breeze.jpg',
 'SHELF_CLOUD': 'shelf.jpg',
 'WALL_CLOUD': 'wall.jpg',
 'MICROBURST': 'microburst.jpg',
 'GUST_FRONT': 'gust_front.jpg',
 'IRIDESCENCE': 'iridescence.jpg',
 'SUN_PILLAR': 'sun_pillar.jpg',
 'CORONA': 'corona.jpg',
 'GLORY': 'glory.jpg',
 'GREEN_FLASH': 'green_flash.jpg',
 'TWILIGHT_COLOURS': 'twilight.jpg',
 'FOEHN': 'foehn.jpg',
 'KATABATIC': 'katabatic.jpg',
 'ANABATIC': 'anabatic.jpg',
 'MONSOON': 'monsoon.jpg',
 'SMOKE': 'smoke.jpg',
 'SPRAY': 'spray.jpg',
 'DRIFTING_DUST': 'drifting_dust.jpg',
 'BLOWING_SAND': 'blowing_sand.jpg',
 'SQUALL': 'squall.jpg',
 'WATERSPOUT': 'waterspout.jpg',
 'LIGHTNING': 'lightning.jpg',
 'DIAMOND_DUST': 'diamond_dust.jpg'}

# dur ranges (inclusive start, exclusive end) and their character
DUR_TRAITS: List[Tuple[int, int, str, str]] = [(1,
  4,
  'در سهيل. تنكسر حدة القيظ ليلاً ويبقى النهار حاراً. البحر دافئ، والكوس ما زال ممكناً على الشرقية.',
  'Suhail dur. Night heat eases while days stay hot. The sea is warm, and Al-Kous is still possible in the east.'),
 (4,
  7,
  'بداية الوسم. الرطوبة الليلية ترتفع، وتظهر أولى فرص السحب الشرقية والمطر الخفيف.',
  'Start of Wasm. Night humidity rises, with the first chance of eastern cloud and light rain.'),
 (7,
  10,
  'الوسم. اعتدال أوضح، وفرصة أمطار أفضل على الجبال والداخل، مع شمال متقطع.',
  'Wasm. Clearer moderation, a better rain chance on the mountains and inland, with an intermittent shamal.'),
 (10, 13, 'آخر الوسم. ضباب فجري يبدأ على الداخلية، والحرارة تنخفض ليلاً.', 'Late Wasm. Dawn fog begins inland and nights turn cooler.'),
 (13,
  16,
  'دخول البرد. شمال أوضح، وموج أنشط في الخليج العربي، وضباب على الطرق فجراً.',
  'Cold season begins. A clearer shamal, a livelier Arabian Gulf, and dawn fog on the roads.'),
 (16,
  19,
  'أبرد الدرور. الجبال قد تقترب من الصفر، والغبار ممكن مع الشمال.',
  'Coldest durs. Mountains may near freezing, and dust is possible with the shamal.'),
 (19,
  22,
  'آخر الشتاء. سريات مبكرة على الجبال الشرقية، وضباب أقل من قلب الشتاء.',
  'Late winter. Early Sarayat on the eastern mountains, with less fog than midwinter.'),
 (22,
  25,
  'السريات. عدم استقرار، برق ومطر جبلي، وحرارة تتقلب.',
  'Sarayat. Unsettled weather, lightning and mountain rain, with swinging temperatures.'),
 (25, 28, 'حر متصاعد. السريات تقل، والرطوبة الساحلية تبدأ.', 'Rising heat. Sarayat fade and coastal humidity begins.'),
 (28,
  31,
  'بداية القيظ. نهار لاهب، وبحر دافئ، وكوس محتمل شرقاً.',
  'Start of the hot season. Scorching days, a warm sea, and possible Al-Kous in the east.'),
 (31, 34, 'القيظ. الحر في ذروته، والأمطار نادرة إلا زخات جبلية عابرة.', 'Peak heat. Rain is rare except brief mountain showers.'),
 (34,
  37,
  'آخر القيظ قبل المساريق. ليالٍ خانقة على الساحل، وسهيل يقترب.',
  'End of the hot season before Masareeq. Stifling coastal nights, and Suhail is near.')]


# --------------------------------------------------------------------------
# WMO classification and live links
# --------------------------------------------------------------------------
CATEGORIES = {
    "hydro": ("ظواهر مائية", "Hydrometeors", "💧", "#0284c7"),
    "litho": ("ظواهر غبارية", "Lithometeors", "🌪️", "#b45309"),
    "electro": ("ظواهر كهربائية", "Electrometeors", "⚡", "#7c3aed"),
    "photo": ("ظواهر ضوئية", "Photometeors", "🌈", "#db2777"),
    "wind": ("رياح محلية", "Local winds", "🌬️", "#0f766e"),
    "cloud": ("السحب وأشكالها", "Clouds", "☁️", "#475569"),
}
CATEGORY_OF = {
    **{c: "hydro" for c in ("FOG", "RAIN", "HAIL", "DRIZZLE", "MIST", "VIRGA", "DEW", "FROST", "DIAMOND_DUST", "SPRAY")},
    **{c: "litho" for c in ("DUST", "SANDSTORM", "HAZE", "SMOKE", "DRIFTING_DUST", "BLOWING_SAND", "DUST_DEVIL", "HABOOB")},
    **{c: "electro" for c in ("THUNDER", "LIGHTNING")},
    **{c: "photo" for c in ("RAINBOW", "HALO", "MIRAGE", "CREPUSCULAR_RAYS", "GREEN_FLASH", "SUN_PILLAR", "CORONA",
                           "IRIDESCENCE", "GLORY", "TWILIGHT_COLOURS")},
    **{c: "wind" for c in ("FOEHN", "KATABATIC", "ANABATIC", "SEA_BREEZE", "LAND_BREEZE", "MONSOON", "SHAMAL", "KOUS",
                          "MICROBURST", "GUST_FRONT", "SQUALL")},
    **{c: "cloud" for c in ("CLOUD", "SHELF_CLOUD", "WALL_CLOUD", "ANVIL", "MAMMATUS", "FUNNEL_CLOUD", "CONTRAIL", "WATERSPOUT")},
}
# phenomenon -> forecast column that tells whether it may happen soon
LIVE_COLUMN = {
    **{c: "Fog Probability" for c in ("FOG", "MIST", "DEW")},
    **{c: "Drizzle Prob" for c in ("RAIN", "DRIZZLE", "VIRGA", "RAINBOW")},
    **{c: "Storm Probability" for c in ("THUNDER", "LIGHTNING", "HAIL", "ANVIL", "MAMMATUS", "SHELF_CLOUD", "WALL_CLOUD",
                                       "MICROBURST", "GUST_FRONT", "SQUALL", "FUNNEL_CLOUD", "WATERSPOUT")},
    **{c: "Shamal Index" for c in ("DUST", "SANDSTORM", "HABOOB", "DRIFTING_DUST", "BLOWING_SAND", "HAZE", "SHAMAL", "DUST_DEVIL")},
    "KOUS": "AlKous Prob",
}
# the phenomenon that best represents each forecast index (used for "phenomenon of the day")
PRIMARY = {"Fog Probability": "FOG", "Drizzle Prob": "RAIN", "Storm Probability": "THUNDER",
           "Shamal Index": "DUST", "AlKous Prob": "KOUS", "cold": "FROST"}

# phenomena tied to cold: checked against the minimum temperature instead of a probability
COLD = {"FROST": 3.0, "DIAMOND_DUST": 0.0}


def all_items() -> List[Dict]:
    out = []
    for c, ta, te, ba, be in PHENOMENA:
        r = RICH.get(c, ("",) * 8)
        out.append({"code": c, "ar": ta, "en": te, "body_ar": ba, "body_en": be, "cat": CATEGORY_OF.get(c, "cloud"),
                    "image": IMAGES.get(c), "def_ar": sentences(ba)[0], "def_en": sentences(be)[0],
                    "how_ar": r[0], "uae_ar": r[1], "tip_ar": r[2], "fact_ar": r[3],
                    "how_en": r[4], "uae_en": r[5], "tip_en": r[6], "fact_en": r[7]})
    return out


def sentences(text: str) -> List[str]:
    """Split on full stops that end a sentence (not decimal points)."""
    parts = [x.strip(" .") for x in re.split(r"(?<!\d)[.؟?!](?!\d)", text) if x.strip(" .")]
    return parts or [text]


def split_body(body: str) -> List[str]:
    parts = sentences(body)
    while len(parts) < 3:
        parts.append(parts[-1])
    return parts[:3]


def field(it: Dict, name: str, lang: str) -> str:
    return it.get(f"{name}_{'ar' if lang == 'ar' else 'en'}", "")


def of_the_day(d: date) -> Dict:
    items = all_items()
    return items[d.timetuple().tm_yday % len(items)]


def live_status(code: str, df: pd.DataFrame, lang: str, now: pd.Timestamp, station_label=None) -> Optional[Dict]:
    """Is this phenomenon likely in the UAE in the next 48 hours, and where/when?"""
    ar = lang == "ar"
    if df is None or df.empty or "TS" not in df:
        return None
    window = df[(df["TS"] >= now.floor("h")) & (df["TS"] <= now.floor("h") + pd.Timedelta(hours=48))]
    if window.empty:
        return None
    label = station_label or (lambda s: s)
    if code in COLD:
        thr = COLD[code]
        row = window.loc[window["Temperature"].idxmin()]
        likely = row["Temperature"] <= thr
        return {"value": float(row["Temperature"]), "unit": "°", "likely": bool(likely),
                "kind": "cold", "level": 80 if likely else max(0, 40 - (row["Temperature"] - thr) * 8),
                "text": (f"أدنى حرارة متوقعة {row['Temperature']:.0f}° في {label(row['Station'])}" if ar
                         else f"Lowest expected {row['Temperature']:.0f}° at {label(row['Station'])}")
                + ((" — الظروف مواتية." if ar else " — conditions are favourable.") if likely else
                   (" — أدفأ من اللازم لتكوّنها." if ar else " — too warm for it to form."))}
    col = LIVE_COLUMN.get(code)
    if not col or col not in window:
        return None
    row = window.loc[window[col].idxmax()]
    v = float(row[col])
    ts = pd.Timestamp(row["TS"])
    days = (ts.normalize() - now.normalize()).days
    if ar:
        when = ("اليوم" if days == 0 else "غداً" if days == 1 else "بعد غد") + f" نحو {ts:%H:00}"
        txt = (f"أعلى احتمال خلال 48 ساعة {v:.0f}٪ في {label(row['Station'])} {when}." if v >= 15
               else "لا تُظهر النماذج فرصة تُذكر لحدوثها خلال 48 ساعة.")
    else:
        when = ("today" if days == 0 else "tomorrow" if days == 1 else "in two days") + f" around {ts:%H:00}"
        txt = (f"Highest chance in 48 h: {v:.0f}% at {label(row['Station'])} {when}." if v >= 15
               else "Models show little chance of it in the next 48 hours.")
    return {"value": v, "unit": "%", "likely": v >= 40, "kind": "prob", "level": v, "text": txt}


# --------------------------------------------------------------------------
# The «درور» calendar
# --------------------------------------------------------------------------
SEASONS = [
    # (first dur, last dur, ar, en, colour)
    (1, 3, "طلوع سهيل", "Suhail rising", "#f97316"),
    (4, 12, "الوسم", "Al Wasm", "#16a34a"),
    (13, 21, "الشتاء", "Winter", "#2563eb"),
    (22, 24, "السرايات", "Al Sarayat", "#7c3aed"),
    (25, 27, "الصيف", "Early summer", "#eab308"),
    (28, 36, "القيظ", "Al Qaiz", "#dc2626"),
]
TEN_AR = {10: "العشر", 20: "العشرين", 30: "الثلاثين", 40: "الأربعين", 50: "الخمسين", 60: "الستين", 70: "السبعين",
          80: "الثمانين", 90: "التسعين", 100: "المئة"}
TEN_EN = {10: "first ten", 20: "twenties", 30: "thirties", 40: "forties", 50: "fifties", 60: "sixties", 70: "seventies",
          80: "eighties", 90: "nineties", 100: "hundred"}
HUNDRED_AR = {1: "المئة الأولى", 2: "المئة الثانية", 3: "المئة الثالثة", 4: "المئة الرابعة"}
HUNDRED_EN = {1: "the first hundred", 2: "the second hundred", 3: "the third hundred", 4: "the fourth hundred"}


def season_of(dur_no: int) -> Tuple[str, str, str]:
    for a, b, ar, en, col in SEASONS:
        if a <= dur_no <= b:
            return ar, en, col
    return SEASONS[-1][2], SEASONS[-1][3], SEASONS[-1][4]


def dur_info(today: date, lang: str) -> Dict:
    """Position in the 36-dur year that starts with Suhail on 14 August."""
    ar = lang == "ar"
    suhail = date(today.year, 8, 14)
    if today < suhail:
        suhail = date(today.year - 1, 8, 14)
    if today.month == 8 and 9 <= today.day <= 13:
        return {"masareeq": True, "dur_no": 36, "day_in": today.day - 8, "day_no": None,
                "title": "الخمس المساريق" if ar else "The five Masareeq days",
                "body": ("هذه الأيام الخمسة قبل طلوع سهيل. القيظ في ذروته، البحر حار، والرياح قد تميل إلى الكوس على الساحل الشرقي."
                         if ar else "The five days before Suhail rises. Peak heat, a hot sea, and possible Al-Kous on the east coast."),
                "season": season_of(36)}
    day_no = (today - suhail).days + 1
    dur_no = min(36, (day_no - 1) // 10 + 1)
    day_in = (day_no - 1) % 10 + 1
    hundred = (day_no - 1) // 100 + 1
    ten = (((day_no - 1) % 100) // 10 + 1) * 10
    trait = next(((ta, te) for a, b, ta, te in DUR_TRAITS if a <= dur_no < b), (DUR_TRAITS[-1][2], DUR_TRAITS[-1][3]))
    title = (f"در {TEN_AR[ten]} من {HUNDRED_AR.get(hundred, 'المئة')}" if ar
             else f"Dur of the {TEN_EN[ten]} in {HUNDRED_EN.get(hundred, 'the hundred')}")
    body = (f"اليوم {day_in} من هذا الدر، والدر رقم {dur_no} من 36، واليوم {day_no} بعد طلوع سهيل. {trait[0]}" if ar
            else f"Day {day_in} of this dur, dur {dur_no} of 36, day {day_no} after the rising of Suhail. {trait[1]}")
    return {"masareeq": False, "dur_no": dur_no, "day_in": day_in, "day_no": day_no, "title": title, "body": body,
            "trait": trait[0] if ar else trait[1], "season": season_of(dur_no)}


def _hide(text: str, it: Dict) -> str:
    """Hide the phenomenon's own name inside a quiz clue."""
    for w in (it["ar"], it["en"]):
        text = re.sub(r"(?i)\b(an? |the )?" + re.escape(w) + r"\b", "…", text) if w.isascii() else text.replace(w, "…")
    return text


# --------------------------------------------------------------------------
# Daily quiz
# --------------------------------------------------------------------------
def quiz(d: date, lang: str, n: int = 5) -> List[Dict]:
    """Questions from the encyclopedia, the same for everyone on the same day."""
    ar = lang == "ar"
    rng = random.Random(d.toordinal())
    items = all_items()
    picks = rng.sample(items, n)
    out = []
    for i, it in enumerate(picks):
        kind = i % 3
        if kind == 0:  # description -> name
            others = rng.sample([x for x in items if x["code"] != it["code"]], 3)
            opts = [it] + others
            rng.shuffle(opts)
            desc = it["def_ar"] if ar else it["def_en"]
            # hide the name inside its own definition
            desc = _hide(desc, it)
            out.append({"q": ("ما الظاهرة التي يصفها هذا التعريف؟\n\n«" + desc + "»") if ar
                        else ("Which phenomenon does this describe?\n\n“" + desc + "”"),
                        "options": [o["ar"] if ar else o["en"] for o in opts],
                        "answer": it["ar"] if ar else it["en"],
                        "explain": it["how_ar"] if ar else it["how_en"]})
        elif kind == 1:  # name -> WMO class
            cats = list(CATEGORIES)
            right = it["cat"]
            opts = [right] + rng.sample([c for c in cats if c != right], 3)
            rng.shuffle(opts)
            out.append({"q": (f"إلى أي فئة تنتمي ظاهرة «{it['ar']}» في تصنيف المنظمة العالمية للأرصاد الجوية؟" if ar
                              else f"Which WMO class does “{it['en']}” belong to?"),
                        "options": [CATEGORIES[c][0 if ar else 1] for c in opts],
                        "answer": CATEGORIES[right][0 if ar else 1],
                        "explain": it["def_ar"] if ar else it["def_en"]})
        else:  # UAE fact -> name
            same = [x for x in items if x["code"] != it["code"] and x["cat"] == it["cat"]]
            rest = [x for x in items if x["code"] != it["code"] and x["cat"] != it["cat"]]
            others = rng.sample(same, min(3, len(same)))
            others += rng.sample(rest, 3 - len(others))
            opts = [it] + others
            rng.shuffle(opts)
            where = it["uae_ar"] if ar else it["uae_en"]
            where = _hide(where, it)
            out.append({"q": ("أي ظاهرة ينطبق عليها هذا الوصف في الإمارات؟\n\n«" + where + "»") if ar
                        else ("Which phenomenon fits this UAE description?\n\n“" + where + "”"),
                        "options": [o["ar"] if ar else o["en"] for o in opts],
                        "answer": it["ar"] if ar else it["en"],
                        "explain": it["fact_ar"] if ar else it["fact_en"]})
    return out


EXPLAIN_SYSTEM = """أنت معلم أرصاد جوية في منصة 71WM بالإمارات. اشرح الظاهرة أو أجب عن السؤال بدقة علمية وبأسلوب يناسب المستوى المحدد.
اربط الشرح بالإمارات وبالبيانات الحية المرفقة إن وُجدت، ولا تخترع أرقاماً غير موجودة فيها.
اكتب بالعربية إن كان الطلب بالعربية، وبالإنجليزية إن كان بالإنجليزية.
قواعد الشكل: لا تستخدم العناوين ولا علامة # ولا الجداول. أكمل كل جملة ولا تتوقف في منتصفها.

- «أطفال» (6–10 سنوات): اكتب 5 أسطر فقط، كل سطر جملة واحدة قصيرة (أقل من 15 كلمة) تبدأ برمز تعبيري مناسب،
  بتشبيهات من حياة الطفل في الإمارات (البحر، البر، المدرسة، الملعب)، بلا مصطلحات صعبة. السطر الأخير سؤال مرح للطفل.
- «طلاب»: 3 أو 4 فقرات قصيرة تشرح الآلية خطوة بخطوة، مع مصطلح علمي أو اثنين بين ** ** مشروحين، ثم سؤال تأملي قصير.
- «مختصون»: 3 أو 4 فقرات مركزة: الفيزياء والشروط الكمية والعتبات، ويمكن استخدام نقاط تبدأ بـ «- »، ثم ملاحظة تنبؤية للإمارات.
لا تتجاوز 200 كلمة في أي مستوى."""


def clean_lines(text: str) -> List[str]:
    """Plain lines from a model reply: no markdown headings/bold markers, no empty lines."""
    out = []
    for ln in text.replace("\r", "").split("\n"):
        ln = re.sub(r"^\s*#{1,6}\s*", "", ln).strip()
        ln = re.sub(r"^\s*[-*•]\s+", "", ln)
        ln = re.sub(r"^\s*\d+[.)]\s+", "", ln)
        ln = ln.replace("**", "").replace("__", "").strip()
        if ln and not re.fullmatch(r"[-–—_*=]{3,}", ln):
            out.append(ln)
    return out


def md_to_html(text: str) -> str:
    """Tiny safe markdown: paragraphs, **bold**, '- ' bullets, headings shown as bold lines."""
    from html import escape
    html, items = [], []

    def flush():
        if items:
            html.append("<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>")
            items.clear()

    for raw in text.replace("\r", "").split("\n"):
        ln = raw.strip()
        if not ln or re.fullmatch(r"[-–—_*=]{3,}", ln):
            flush()
            continue
        head = re.match(r"^#{1,6}\s*(.+)$", ln)
        bullet = re.match(r"^(?:[-*•]|\d+[.)])\s+(.+)$", ln)
        body = escape(head.group(1) if head else bullet.group(1) if bullet else ln)
        body = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", body)
        if bullet:
            items.append(body)
            continue
        flush()
        html.append(f"<p class='hd'>{body}</p>" if head else f"<p>{body}</p>")
    flush()
    return "".join(html)
