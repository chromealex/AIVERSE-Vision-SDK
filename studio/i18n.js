// Vision SDK interface language. Studio chooses it; the panel follows.
// Protocol: a page asks its host with {type:'aiverse:get-locale'} and the host answers, and
// announces every later change, with {type:'aiverse:locale',locale:'en'|'ru'}.
// Without an answer the panel stays in English, the language of Studio.
// Source strings are Russian. Translation replaces known phrases inside text, attributes and
// canvas labels, so the tools keep a single implementation for both languages.
(()=>{
const EN={
// Studio shell
'Инструменты':'Tools','Модели':'Models','Видео и метрики':'Video and metrics','Сведение камер':'Camera matching',
'Датасеты':'Datasets','Посылки':'Parcels','Позы людей':'Human poses','Загрузка проходов':'Aisle occupancy',
'План склада':'Warehouse layout','Склад в 3D':'Warehouse in 3D','Примеры':'Examples',
'Состав установленного пакета и отдельные модели, использованные в примерах. Внешние веса не загружаются автоматически.':'What the installed package contains and the separate models used in the examples. External weights are never downloaded automatically.',
'Загрузите одно или два локальных видео. Сравните записи, проверьте синхронизацию, частоту кадров, пропуски и буфер воспроизведения.':'Load one or two local videos. Compare the recordings and check synchronization, frame rate, dropped frames and the playback buffer.',
'Сопоставляйте объекты разных категорий на двух записях. Загрузите детекции JSON, укажите четыре общие точки и сдвиг времени. В демо показаны синтетические данные.':'Match objects of any category across two recordings. Load JSON detections, mark four shared points and set the time offset. The demo uses synthetic data.',
'Добавьте фотографии или папку, создайте категории и обведите объекты. Сохраните разметку в JSON. Дообучение модели выполняется отдельно.':'Add photos or a folder, create categories and outline objects. Save the annotations as JSON. Model fine-tuning runs separately.',
'Откройте видео конвейера и выберите линию подсчёта. Номера и контуры помогают проверить проходы. При перекрытиях возможны пропуски. Для покадрового просмотра подключите готовый анализ JSON.':'Open a conveyor video and choose a counting line. Numbers and outlines help verify each pass. Overlaps can cause misses. For frame-by-frame review, load a precomputed JSON analysis.',
'Покадровый просмотр готовых скелетов и выносок. Обработка выполняется отдельно, видео остаётся на устройстве.':'Frame-by-frame review of precomputed skeletons and callouts. Processing runs separately and the video stays on the device.',
'Импортируйте поминутные значения из CSV по четырём проходам. Сравните прогноз на две минуты с фактической загрузкой и оцените ошибку.':'Import per-minute values for four aisles from CSV. Compare a two-minute forecast with the recorded occupancy and measure the error.',
'Остановите видео на кадре с видом сверху. Нарисуйте стеллажи и проходы, затем проверьте схему в объёме. Высота условная.':'Pause the video on an overhead frame. Draw shelves and aisles, then check the layout in 3D. Heights are illustrative.',
'Осмотрите демонстрационный склад с разных ракурсов. Переключайте крышу и освещение. Сцена иллюстративная и не зависит от загруженного видео.':'Explore a sample warehouse from different viewpoints. Toggle the roof and lighting. The scene is illustrative and independent of the loaded video.',
// Camera matching
'AIVERSE Vision · Совмещение камер':'AIVERSE Vision · Camera matching','Совмещение камер':'Camera matching',
'Один номер для объекта на разных ракурсах. Сопоставление действует в общей размеченной зоне.':'One number per object across views. Matching applies inside the marked shared zone.',
'Демо':'Demo','Видео А':'Video A','Видео Б':'Video B','Детекции JSON':'JSON detections','Сдвиг Б, мс':'Offset B, ms','Разметить зону':'Mark zone',
'наблюдений без номера':'observations without a number','на обеих камерах':'on both cameras','за сеанс':'this session','в кадре':'in frame',
'КАМЕРА А':'CAMERA A','КАМЕРА Б':'CAMERA B','Вид сверху':'Top view','Обратный ракурс':'Reverse view','Выберите файл':'Choose a file',
'Пуск':'Play','Пауза':'Pause','Сначала':'Restart','Время':'Time','Вне зоны':'Outside zone','Уточняется':'Pending',
'Сотрудник':'Worker','Тележка':'Cart','Посылка':'Parcel',
'Как подключить свои камеры и категории':'How to connect your own cameras and categories',
'Загрузите два видео с общим участком пола. Сдвиг задаёт время Б минус время А для одного события. Отметьте на А четыре угла по периметру. На Б нажмите те же физические точки в том же порядке, даже если изображение зеркальное. Вне общей зоны объекты не учитываются.':'Load two videos that share part of the floor. The offset is time B minus time A for the same event. Mark four corners around the perimeter on A. On B, click the same physical points in the same order, even if the image is mirrored. Objects outside the shared zone are ignored.',
'Без файла разметки используется встроенный детектор посылок. Для людей, транспорта или своих классов загрузите JSON от детектора. Каждый кадр содержит время в миллисекундах от начала своего файла. Нужны устойчивые локальные номера, одинаковые названия классов и нормированные прямоугольники [x, y, ширина, высота]. Точка опоры по умолчанию внизу по центру. Поле foot задаёт её точнее. Кадры с пустыми списками обязательны при пропаже объектов. Допуск по времени 80 мс.':'Without a detections file the built-in parcel detector is used. For people, vehicles or your own classes, load JSON from a detector. Each frame carries its time in milliseconds from the start of its file. Local numbers must be stable, class names identical and rectangles normalized as [x, y, width, height]. The anchor point defaults to the bottom center; the foot field sets it precisely. Frames with empty lists are required when objects disappear. Time tolerance is 80 ms.',
'Номер действует в текущем сеансе. Перемотка, смена видео, разметки или задержки сбрасывает нумерацию. Работа локальная. При долгом исчезновении возможен новый номер. Счётчик за сеанс отражает выданные номера.':'A number lasts for the current session. Seeking or changing a video, the zone or the offset resets numbering. Everything runs locally. After a long absence an object can get a new number. The session counter shows the numbers issued.',
'Синтетическое демо · На 4-й секунде сотрудник пропадает из вида камеры Б и возвращается с прежним номером.':'Synthetic demo · At 4 s the worker leaves camera B and returns with the same number.',
'Камера А · Отметьте 4 угла общей зоны по периметру.':'Camera A · Mark the 4 corners of the shared zone around the perimeter.',
'Камера Б · Отметьте те же четыре точки в том же порядке.':'Camera B · Mark the same four points in the same order.',
'Углы должны идти по периметру. Повторите разметку.':'Corners must follow the perimeter. Mark them again.',
'Выберите два видео и отметьте общую зону.':'Choose two videos and mark the shared zone.',
'Сначала выберите две видеозаписи.':'Choose two video recordings first.','Сначала загрузите обе записи.':'Load both recordings first.',
'Нет общего интервала двух видео.':'The two videos do not overlap in time.','Не удалось декодировать видео.':'Could not decode the video.',
'Детекции загружены. Завершите разметку общей зоны.':'Detections loaded. Finish marking the shared zone.',
'Проверьте время, локальные номера и координаты в JSON.':'Check the times, local numbers and coordinates in the JSON.',
'Загрузите записи и завершите разметку общей зоны.':'Load the recordings and finish marking the shared zone.',
'Браузер не смог запустить записи.':'The browser could not play the recordings.',
'Категории и локальные номера из файла детекций.':'Categories and local numbers from the detections file.',
'Распознавание посылок по двум видео.':'Detecting parcels in both videos.',
'Ожидание синхронного кадра…':'Waiting for a synchronized frame…',
'Кадры не синхронизированы. Проверьте сдвиг и частоту детекций.':'Frames are not synchronized. Check the offset and detection rate.',
// Datasets
'Dataset Manager · Датасеты':'Dataset Manager','Разметка кадров':'Frame annotation','+ Папка':'+ Folder','+ Фото':'+ Photos',
'Открыть набор':'Open set','Сохранить набор':'Save set','Новая категория':'New category','Название категории':'Category name','+ Категория':'+ Category',
'JPEG, PNG, WebP · до 32 МиБ изображений. Используйте обезличенные фото. Сохраните набор до закрытия панели. Файл содержит снимки и разметку.':'JPEG, PNG, WebP · up to 32 MiB of images. Use anonymized photos. Save the set before closing the panel. The file contains the images and annotations.',
'Добавьте фотографии или откройте сохранённый набор.':'Add photos or open a saved set.','Дообучение модели посылок':'Parcel model fine-tuning',
'Человек':'Person','Автомобиль':'Car','Поезд':'Train','Грузовик':'Truck','Автобус':'Bus','Погрузчик':'Forklift','Промышленный робот':'Industrial robot','Конвейер':'Conveyor',
'Велосипед':'Bicycle','Мотоцикл':'Motorcycle','Трицикл':'Tricycle',
'Разметка':'Annotation','Проверка':'Review','Выборка':'Split','Фото для разметки':'Photos to annotate',
'Отметьте контур точками. Выборка назначается всей серии.':'Outline with points. The split applies to the whole series.',
'· завершите контур или отмените шаг.':'· finish the outline or undo a step.','Вершин':'Vertices',
'На проверку':'To review','Без контуров':'No outlines','Проверить контуры':'Check outlines','проверено ·':'reviewed ·','объектов':'objects',
'Завершить объект':'Finish object','Отменить шаг':'Undo step','Подтвердить кадр':'Confirm frame','Подтвердить пустой':'Confirm empty',
'Вернуть на проверку':'Return to review','Убрать фото':'Remove photo','Вернуть фото':'Restore photo','Назад':'Back','Далее':'Next',
'Добавлено':'Added','· пропущено':'· skipped','(повтор или формат).':'(duplicate or format).','Проверяю изображения…':'Checking images…',
'Не удалось добавить набор. Проверьте файлы, лимит и выборки серий.':'Could not add the set. Check the files, the limit and the series splits.',
'Проверьте формат, разметку и размер набора.':'Check the format, annotations and set size.',
'Есть изменения. Сохраните набор в файл.':'Unsaved changes. Save the set to a file.',
'Введите уникальное название. До 100 своих категорий.':'Enter a unique name. Up to 100 custom categories.',
'Файл больше 48 МиБ. Разделите набор.':'The file exceeds 48 MiB. Split the set.','Проверьте загрузку файла перед закрытием.':'Check that the file downloaded before closing.',
'Фото уже в наборе.':'The photo is already in the set.','Подтверждённые фото посылок · обучение':'Confirmed parcel photos · training','· проверка':'· validation',
'Проверьте все контуры на каждом снимке ленты. Назначьте две разные серии для обучения и проверки. Сохраните набор и запустите review_parcels.py из Vision SDK. Пользовательские категории доступны для разметки.':'Check every outline on each conveyor image. Assign two different series to training and validation. Save the set and run review_parcels.py from Vision SDK. Custom categories are available for annotation.',
'Обучение':'Training','Фото':'Photo',
// Parcels and other examples
'Parcel counter · Подсчёт посылок':'Parcel counter','Multi-camera · Совмещение камер ↗':'Multi-camera ↗','Совмещение камер ↗':'Camera matching ↗',
'Посылки на конвейере':'Parcels on a conveyor','Пример видео':'Sample video','Локальное видео':'Local video','Открыть видео':'Open video','Открыть файл':'Open file','Анализ JSON':'JSON analysis',
'Откройте видео с посылками. Видео обрабатывается локально.':'Open a parcel video. The video is processed locally.','Откройте видео с посылками':'Open a parcel video',
'Автоматический режим · выберите локальное видео конвейера.':'Automatic mode · choose a local conveyor video.','· Автоматический подсчёт ·':'· Automatic count ·',
'Загрузка…':'Loading…','Не удалось открыть видео. Проверьте формат.':'Could not open the video. Check the format.','Воспроизведение недоступно':'Playback unavailable',
'Синтетический тест · одна прямоугольная упаковка. При одинаковой яркости граница исчезает.':'Synthetic test · one rectangular package. At equal brightness the edge disappears.',
'/ 255 · лента 90 / 255':'/ 255 · belt 90 / 255','Яркость упаковки':'Package brightness','Тест контраста':'Contrast test','Тест':'Test',
'Контрольная линия':'Counting line','Положение линии':'Line position','Горизонтальная линия':'Horizontal line','Вертикальная линия':'Vertical line','Слева':'Left','Справа':'Right','По центру':'Center',
'Прошло: 0':'Passed: 0','Прошло:':'Passed:','Видимые номера —':'Visible numbers —','Видимые номера':'Visible numbers','В зоне —':'In zone —','В кадре:':'In frame:','Оценка:':'Estimate:',
'· Резерв по рамкам:':'· Box fallback:','· После калибровки:':'· After calibration:','Сбросить счёт':'Reset count','Скорость':'Speed','Позиция видео':'Video position',
'Выноски':'Callouts','Грани 3D':'3D faces','Маски':'Masks','Плотная укладка':'Dense packing','Один проход · 224':'Single pass · 224','Три масштаба':'Three scales','По рамкам':'By boxes',
'Один проход · экспериментальная модель. Проверьте маски и пропуски.':'Single pass · experimental model. Check masks and misses.',
'Три масштаба · 224, 160 и 112. Проверьте маски крупных посылок.':'Three scales · 224, 160 and 112. Check the masks of large parcels.',
'Маски посылок · проверьте границы соседних коробок.':'Parcel masks · check the edges of neighbouring boxes.',
'Загружен анализ DINOv2':'DINOv2 analysis loaded','Загружены маски объектов':'Object masks loaded','Проверьте файл анализа и соответствие видео':'Check the analysis file and that it matches the video','Результаты из файла':'Results from file',
'Выноски работают в 2D и 3D. Грани показаны только при различимом сгибе упаковки. Глубина оценочная. ✓ — посылка учтена. Один номер засчитывается один раз в любом направлении. Перемотка, смена линии, видео или режима начинают новый отсчёт. После потери рамки номер может измениться.':'Callouts work in 2D and 3D. Faces appear only where a package fold is visible. Depth is estimated. ✓ means the parcel was counted. Each number counts once in either direction. Seeking or changing the line, video or mode starts a new count. A number can change after a box is lost.',
'Счётчик показывает оценку числа видимых посылок в текущем кадре. В плотной укладке цвет маски зависит от номера. В обычном режиме цвет обозначает положение в кадре. Соседние упаковки могут сливаться, а блики — давать лишние рамки.':'The counter estimates the number of visible parcels in the current frame. In dense packing the mask colour follows the number. In normal mode the colour shows the position in the frame. Neighbouring packages can merge and glare can add extra boxes.',
'Экспериментальная оценка по всему кадру без рамок. На пустой ленте и при редких посылках возможен завышенный результат. Для калибровки сверьте 6 кадров этого видео с интервалом от секунды. Используются только более ранние сверки в диапазоне 0–24.':'Experimental whole-frame estimate without boxes. An empty belt or sparse parcels can give an inflated result. To calibrate, check 6 frames of this video at least a second apart. Only earlier checks in the range 0–24 are used.',
'Поставьте видео на паузу и укажите число видимых посылок.':'Pause the video and enter the number of visible parcels.','Посылок вручную':'Parcels by hand','Сверить':'Check',
'Калибровка ·':'Calibration ·','Сверок для поправки ·':'Checks for correction ·','из 6 более ранних кадров':'of 6 earlier frames','Общая оценка':'Overall estimate',
'На паузе появится вторая оценка с поправкой на освещение.':'When paused, a second estimate corrected for lighting appears.','· С поправкой на свет':'· Light-corrected','· С поправкой':'· Corrected',
'· Оценки расходятся, проверьте вручную.':'· Estimates disagree, check by hand.','· Завышено':'· Over','· Занижено':'· Under','· На':'· On','· Средняя абсолютная ошибка':'· Mean absolute error',
'проверенных кадрах ошибка до и после калибровки':'checked frames, error before and after calibration','Совпадения':'Matches','Проверка рамок':'Box check','Кадр с рамками посылок':'Frame with parcel boxes',
'Сводка по текущему режиму для всех роликов до закрытия страницы. Локальные файлы получают номера без имён и путей.':'Summary of the current mode for all clips until the page closes. Local files get numbers without names or paths.',
'Скачать CSV':'Download CSV','Обновить':'Refresh','Оригинал на Wikimedia Commons':'Original on Wikimedia Commons','Первые 25 секунд · без звука ·':'First 25 seconds · muted ·','Видео BRS2 · Marc Auledas Noguera ·':'BRS2 video · Marc Auledas Noguera ·',
'Fanuc · вертикальное видео':'Fanuc · vertical video','Fanuc · сортировка':'Fanuc · sorting','SICK · измерение':'SICK · measurement','SLAM · маркировка':'SLAM · labelling','SLAM · общий план':'SLAM · wide shot','Светлые пачки · вид сверху':'Light stacks · top view',
'Локальный файл ·':'Local file ·',
// Poses
'Позы людей · Vision SDK':'Human poses · Vision SDK','Проверка поз по кадрам':'Pose review by frame','＋ Открыть записи':'＋ Open recordings','Выберите один или несколько файлов':'Choose one or more files',
'Такие файлы создаёт':'These files are created by','после обработки видео в Vision SDK. Обычный MP4 откройте в разделе «Видео и метрики».':'after processing a video in Vision SDK. Open a plain MP4 in “Video and metrics”.',
'. В каждом уже есть видео со скелетами, выносками и числом найденных фигур.':'. Each already contains the video with skeletons, callouts and the number of figures found.',
'Локальный просмотр':'Local review','Запись':'Recording','Кадр записи':'Recording frame','Кадр':'Frame','Предыдущий кадр':'Previous frame','Следующий кадр':'Next frame','Смотреть':'Watch',
'Поз в кадре ·':'Poses in frame ·','Совпало':'Matched','· Без пары':'· Unpaired','Без ручной разметки':'No manual labels','Пустой кадр':'Empty frame','кадров/с':'fps','Проверка записи…':'Checking recording…',
'Высота столбца показывает число поз. Зелёным отмечены полные совпадения с разметкой, жёлтым — расхождения. Номер выноски действует только внутри записи.':'Bar height shows the number of poses. Green marks full matches with the labels, yellow marks differences. A callout number applies only within its recording.',
'Видео и отчёт различаются по размеру или длительности.':'The video and report differ in size or duration.','Не удалось запустить видео.':'Could not start the video.','Ошибка чтения':'Read error',
'Проверьте файл .pose.json. Данные не прошли проверку.':'Check the .pose.json file. The data failed validation.','Багажная лента':'Baggage belt','Магазин':'Shop','Склад 1':'Warehouse 1','Склад 2':'Warehouse 2',
// Models
'Vision SDK · Модели':'Vision SDK · Models','В пакете · работает локально':'In the package · runs locally','Внешние модели · запускались отдельно':'External models · run separately',
'Детектор посылок':'Parcel detector','Проверка посылок · 32 × 32':'Parcel check · 32 × 32','Сегментация посылок':'Parcel segmentation','Оценка количества':'Count estimate',
'Находит отдельные посылки в плотных группах. Возвращает рамки объектов.':'Finds individual parcels in dense groups. Returns object boxes.',
'Экспериментальный детектор для плотных групп. Обрабатывает весь кадр за один проход. Отдельная модель проверяет текстуру и границы каждой найденной области. Проверьте результат на своей записи.':'Experimental detector for dense groups. Processes the whole frame in one pass. A separate model checks the texture and edges of each region found. Verify the result on your own recording.',
'В режиме «Три масштаба» повторно проверяет пропущенные рамки по исходному и отражённому фрагментам кадра. Маска должна сохранять форму при изменении границ фрагмента.':'In “Three scales” mode it rechecks missed boxes on the original and mirrored crops of the frame. The mask must keep its shape when the crop borders change.',
'Строит отдельную маску внутри каждой найденной области. Соседние предметы могут сливаться.':'Builds a separate mask inside each region found. Neighbouring items can merge.',
'Оценивает число посылок по всему кадру. Этот режим не выдаёт индивидуальные номера.':'Estimates the number of parcels over the whole frame. This mode gives no individual numbers.',
'Детекция транспорта на дорожных записях и поездов. Не определяет марку и цвет.':'Detects vehicles in road footage and trains. Does not identify make or colour.',
'Оценка поз нескольких людей по видимым суставам без установления личности. Готовые записи .pose.json открываются в разделе «Позы людей».':'Multi-person pose estimation from visible joints without identifying anyone. Finished .pose.json recordings open in “Human poses”.',
'Извлечение признаков для отдельной обработки видео с посылками. Требуется дополнительный детектор.':'Feature extraction for separate processing of parcel videos. Requires an additional detector.',
'Для других категорий загрузите результаты детекции в JSON через «Сведение камер». Создание категории в «Датасетах» сохраняет разметку. Обучение выполняется отдельно.':'For other categories, load detection results as JSON in “Camera matching”. Creating a category in “Datasets” keeps its annotations. Training runs separately.',
'Добавить камеру':'Add camera',
'на нескольких камерах':'on several cameras',
'Выбрать видео':'Choose video',
'Сдвиг, мс':'Offset, ms',
'Выберите видео первой камеры. Кнопкой «Добавить камеру» подключайте дополнительные ракурсы. Для каждого укажите сдвиг относительно первой записи и отметьте те же четыре точки пола в том же порядке. Вне общей зоны объекты не учитываются.':'Choose a video for the first camera. Use “Add camera” to connect more views. For each one, set its offset from the first recording and mark the same four floor points in the same order. Objects outside the shared zone are not counted.',
'Распознавание посылок.':'Parcel detection.',
'Нет общего интервала записей.':'The recordings have no common interval.',
'Сначала выберите видео для каждой камеры.':'Choose a video for each camera first.',
'Выберите видео для добавленной камеры.':'Choose a video for the added camera.',
'Загрузите видео и отметьте общую зону.':'Load the videos and mark the shared zone.',
'Сначала загрузите видео для каждой камеры.':'Load a video for each camera first.',
'Начните с одной записи и добавляйте другие камеры по мере необходимости. Загрузите детекции JSON, укажите четыре общие точки и сдвиг времени. В демо показаны синтетические данные.':'Start with one recording and add more cameras as needed. Load detections as JSON, set four shared points and the time offset. The demo shows synthetic data.',
'Синтетическое демо':'Synthetic demo',
'Отметьте 4 угла общей зоны по периметру.':'Mark the 4 corners of the shared zone around the perimeter.',
'Отметьте те же четыре точки в том же порядке.':'Mark the same four points in the same order.',
'Камера':'Camera',
'Папка':'Folder',
'Категория':'Category',
'повтор или формат':'duplicate or format',
'WebP · до 32 МиБ изображений. Используйте обезличенные фото. Сохраните набор до закрытия панели. Файл содержит снимки и разметку.':'WebP · up to 32 MiB of images. Use anonymised photos. Save the set before closing the panel. The file contains the images and annotations.',
'Посылки с контурами и номерами на конвейере':'Parcels with outlines and numbers on a conveyor',
'Контуры и номера посылок':'Parcel outlines and numbers',
'Результат распознавания машин на видео с дороги':'Vehicle detection result on road footage',
'Транспорт · пример с внешней моделью':'Vehicles · example with an external model',
'Подключение к проекту':'Adding it to a project',
'Для игры на AIVERSE распакуйте архив Vision-SDK-Runtime в папку':'For an AIVERSE game, unpack the Vision-SDK-Runtime archive into the project’s',
'проекта, включите':'folder, enable',
'в разделе':'in the',
'файла':'section of',
'и пересоберите игру. Через C++ и Lua можно получить список камер, назначить источник первой и добавить следующие. Анализ видео, просмотр поз и разметка доступны в демо Studio.':'and rebuild the game. From C++ and Lua you can list cameras, assign a source to the first one and add more. Video analysis, pose review and annotation are available in the Studio demo.',
'Открыть демо':'Open a demo',
'Источники кадров':'Image sources',
'Кадры уменьшены и дополнены разметкой.':'Frames are downscaled and annotated.',
'Ссылки на оригиналы и лицензии приведены в README пакета Vision SDK.':'Links to the originals and licenses are in the Vision SDK package README.',
'Обзор Vision SDK':'Vision SDK overview',
'Примеры анализа видео и подключения камер в проектах AIVERSE.':'Examples of video analysis and connecting cameras in AIVERSE projects.',
'Встроенные и внешние модели':'Built-in and external models',
'Воспроизведение, FPS и пропущенные кадры':'Playback, FPS and dropped frames',
'Калибровка и синхронизация ракурсов':'Calibrating and syncing views',
'Разметка фотографий и экспорт':'Photo annotation and export',
'Контуры, сегментация и подсчёт':'Outlines, segmentation and counting',
'Видео с готовой разметкой скелета':'Video with ready skeleton annotations',
'Прогноз по истории загрузки':'Forecast from load history',
'Создание плана по кадру':'Building a plan from a frame',
'Пример объёмной сцены':'Sample 3D scene',
// Short words last; they only match whole words
'из':'of','с':'s'
};
const keys=Object.keys(EN).sort((a,b)=>b.length-a.length);
const esc=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
const re=new RegExp('(?<![А-Яа-яЁё])('+keys.map(esc).join('|')+')(?![А-Яа-яЁё])','g');
const cyr=/[А-Яа-яЁё№]/;
let locale='en';
const original=new WeakMap();
function toEn(text){
  if(typeof text!=='string'||!cyr.test(text))return text;
  return text.replace(re,m=>EN[m]).replace(/№(?=\s?\d)/g,'#');
}
const translate=text=>locale==='en'?toEn(text):text;
const ATTRS=['placeholder','aria-label','title','alt'];
function apply(node){
  if(node.nodeType===3){
    const source=original.has(node)&&(toEn(original.get(node))===node.data||original.get(node)===node.data)?original.get(node):node.data;
    if(!cyr.test(source)&&!original.has(node))return;
    original.set(node,source);
    const next=locale==='en'?translate(source):source;
    if(node.data!==next)node.data=next;
    return;
  }
  if(node.nodeType!==1||node.tagName==='SCRIPT'||node.tagName==='STYLE'||node.tagName==='TEXTAREA')return;
  for(const name of ATTRS){
    if(!node.hasAttribute(name))continue;
    const key='data-ru-'+name,value=node.getAttribute(name);
    let source=node.getAttribute(key);
    if(source===null||(toEn(source)!==value&&source!==value)){if(!cyr.test(value))continue;source=value;node.setAttribute(key,source)}
    const next=locale==='en'?translate(source):source;
    if(value!==next)node.setAttribute(name,next);
  }
  if(node.tagName==='TITLE'&&node.ownerDocument)node.ownerDocument.title=locale==='en'?toEn(node.textContent):node.textContent;
  for(let child=node.firstChild;child;child=child.nextSibling)apply(child);
}
let observing=false;
function start(){
  if(observing||!document.documentElement)return;
  observing=true;
  new MutationObserver(list=>{for(const m of list){
    if(m.type==='characterData')apply(m.target);
    else if(m.type==='attributes')apply(m.target);
    else for(const n of m.addedNodes)apply(n);
  }}).observe(document.documentElement,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:ATTRS});
}
for(const name of ['fillText','strokeText','measureText']){
  const native=CanvasRenderingContext2D.prototype[name];
  CanvasRenderingContext2D.prototype[name]=function(text,...rest){return native.call(this,translate(text),...rest)};
}
function setLocale(next){
  next=String(next||'').toLowerCase().startsWith('ru')?'ru':'en';
  locale=next;
  document.documentElement.lang=next;
  apply(document.documentElement);
  start();
  dispatchEvent(new CustomEvent('aiverse:locale',{detail:next}));
}
addEventListener('message',e=>{
  if(e.source===parent&&e.data&&e.data.type==='aiverse:locale')setLocale(e.data.locale);
});
window.visionLocale={get:()=>locale,set:setLocale,translate};
const ready=()=>{setLocale(locale);if(parent!==window)parent.postMessage({type:'aiverse:get-locale'},'*')};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',ready);else ready();
})();
