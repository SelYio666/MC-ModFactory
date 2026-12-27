"""Select a local JDK and a pinned Gradle install without changing system settings."""
import hashlib
import os
import re
import shutil
from pathlib import Path
from .schema import read, require

BASE = Path(__file__).resolve().parents[1]
VERSION = '9.2.1'
WRAPPER_SHA = '423cb469ccc0ecc31f0e4e1c309976198ccb734cdcbb7029d4bda0f18f57e8d9'
ZIP_SHA = '72f44c9f8ebcb1af43838f45ee5c4aa9c5444898b3468ab3f4af7b6076c5bc3f'
SCRIPTS = ('gradlew', 'gradlew.bat', 'gradle/wrapper/gradle-wrapper.jar',
           'gradle/wrapper/gradle-wrapper.properties')
WIN = os.name == 'nt'


def wrapper_files():
    parts = {s:(BASE/s).read_bytes() for s in SCRIPTS}
    require(hashlib.sha256(parts[SCRIPTS[2]]).hexdigest() == WRAPPER_SHA,
            'Gradle Wrapper JAR 校验失败，请恢复原始文件')
    props = parts[SCRIPTS[3]].decode('ascii').replace('\\:', ':').splitlines()
    url = f'https://services.gradle.org/distributions/gradle-{VERSION}-bin.zip'
    require([p for p in props if p.startswith('distributionUrl')] == ['distributionUrl='+url] and
            [p for p in props if p.startswith('distributionSha256Sum')] == ['distributionSha256Sum='+ZIP_SHA],
            'Gradle 版本或下载校验值已更改')
    for license_file in sorted((BASE/'licenses').glob('*.txt')):
        parts['licenses/'+license_file.name] = license_file.read_bytes()
    return parts


def environment(root, online=False, inspect=False):
    wrapper_files()
    env = os.environ.copy()
    config = root/'local.json'
    local = read(config) if config.is_file() else {}
    configured = env.get('FACTORY_WORKSHOP') or local.get('workshop')
    workshop = Path(configured).expanduser().resolve() if configured else root.parent/'MC-Workshop'
    if configured:
        require(workshop.is_dir(), '配置的 MC-Workshop 不存在，请修正 local.json 或 FACTORY_WORKSHOP')
    use_workshop = bool(configured) or (not local.get('jdk') and (workshop/'jdk21').is_dir())
    if use_workshop:
        env['JAVA_HOME'] = str(workshop/'jdk21')
        env['GRADLE_USER_HOME'] = str(workshop/'.cache')
    elif local.get('jdk'):
        env['JAVA_HOME'] = str(Path(local['jdk']).expanduser().resolve())
        if (root/'.local'/'installed-v3').is_file():
            env['GRADLE_USER_HOME'] = str(root/'.local'/'gradle')
    elif not env.get('JAVA_HOME') and shutil.which('javac'):
        env['JAVA_HOME'] = str(Path(shutil.which('javac')).resolve().parents[1])
    hint = '请安装 64 位 JDK 21，并设置 JAVA_HOME 或使用菜单 9 配置 JDK 目录'
    require(env.get('JAVA_HOME'), hint)
    jdk = Path(env['JAVA_HOME'])
    java = jdk/'bin'/('java.exe' if WIN else 'java')
    require(java.is_file() and (java.parent/('javac.exe' if WIN else 'javac')).is_file(), hint)
    release = jdk/'release'
    require(release.is_file(), hint)
    info = release.read_text('utf8')
    require(re.search(r'^JAVA_VERSION="21(?:\.|")',info,re.M)
            and re.search(r'^OS_ARCH="[^"]*(64|s390x)[^"]*"',info,re.M), hint)

    exe = 'gradle.bat' if WIN else 'gradle'
    gradle = workshop/'gradle'/'bin'/exe if use_workshop else Path(shutil.which('gradle') or '')
    if not (gradle.is_file() and (gradle.resolve().parents[1]/'lib'/f'gradle-launcher-{VERSION}.jar').is_file()):
        gradle = BASE/('gradlew.bat' if WIN else 'gradlew')
        cache = Path(env.get('GRADLE_USER_HOME') or Path.home()/'.gradle')
        dists = cache/'wrapper'/'dists'/f'gradle-{VERSION}-bin'
        if not (online or inspect or any(dists.glob(f'*/gradle-{VERSION}/bin/{exe}'))):
            raise ValueError('缺少 Gradle 9.2.1，首次运行请选择菜单 9 联网初始化或执行 factory.py setup --online')
    env['JAVA_TOOL_OPTIONS'] = env.get('JAVA_TOOL_OPTIONS','')+' -XX:ActiveProcessorCount=3 -Dfile.encoding=UTF-8'
    return str(gradle),env
