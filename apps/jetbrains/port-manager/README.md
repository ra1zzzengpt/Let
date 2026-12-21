# Let Port Manager

[Скачать ZIP](dist/let-port-manager-1.0.0.zip) → Install Plugin from Disk, JetBrains 2026.2+, Linux с `iproute2`.
Кнопка разъёма в той же группе Run, что и Docker Build. Также Tools → Let Port Manager.

Снимок слушающих TCP и несоединённых UDP-сокетов этой машины через `ss`, без сетевого опроса.
Поиск по порту, адресу, процессу, PID или пути; сортировка, Copy port и ручной Refresh.
Project only проверяет рабочий каталог из `/proc/PID/cwd`, а не принадлежность процесса IDE.
Если ОС не раскрывает владельца, строка остаётся без PID. Процессы не останавливаются.
