; Inno Setup скрипт для SmartSorterPro
; Требуется Inno Setup 6+ (https://jrsoftware.org/isdl.php)

#define MyAppName "SmartSorterPro"
#define MyAppVersion "2.1.0"
#define MyAppPublisher "SmartSorterPro"
#define MyAppURL "https://github.com/yourusername/SmartSorterPro"
#define MyAppExeName "SmartSorterPro.exe"

[Setup]
; Уникальный ID приложения (можно сгенерировать свой)
AppId={{B8F4A2D1-3E5C-4A7B-9D6F-1C2E8A0B3F7D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
; Путь для выходного файла установщика
OutputDir=Output
OutputBaseFilename=SmartSorterPro_Setup_v{#MyAppVersion}
; Иконка установщика
SetupIconFile=icon.ico
; Иконка для "Удаление программы"
UninstallDisplayIcon={app}\{#MyAppExeName}
; Сжатие
Compression=lzma2/ultra64
SolidCompression=yes
; Размер диска для установки (минимально 150 MB)
ExtraDiskSpaceRequired=157286400
; Права: установка для всех пользователей
PrivilegesRequired=admin
; Язык
LanguageDetectionMethod=locale
ShowLanguageDialog=auto

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на &рабочем столе"; GroupDescription: "Дополнительные ярлыки:"; Flags: checkedonce
Name: "quicklaunchicon"; Description: "Создать ярлык в &панели быстрого запуска"; GroupDescription: "Дополнительные ярлыки:"; Flags: checkedonce; OnlyBelowVersion: 6.01; Check: not IsAdminInstallMode

[Files]
; Основной исполняемый файл
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
; Иконка (на всякий случай внутри папки приложения)
Source: "icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Ярлык в меню Пуск
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"
; Ярлык удаления в меню Пуск
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"; IconFilename: "{app}\icon.ico"
; Ярлык на рабочем столе (опционально)
Name: "{commondesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"; Tasks: desktopicon

[Run]
; Запуск после установки (если пользователь не выбрал "тихий режим")
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить {#MyAppName}"; Flags: postinstall nowait skipifsilent unchecked

[UninstallRun]
; Действия при удалении (пока ничего)

[Code]
// Функция для проверки, нужно ли показывать страницу выбора языка
function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
end;
