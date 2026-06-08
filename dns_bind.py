"""
DNS 服务器部署脚本 (BIND9)
功能：自动安装 BIND9，配置简单的正向和反向解析区域，启动服务并验证
适用系统：Ubuntu/Debian (基于 apt) 和 CentOS/RHEL (基于 yum)
"""

import os
import sys
import subprocess
import shutil
import time
from datetime import datetime

#配置区域
domain_name = 'test.com'  #主域名
dns_server_ip = '121.89.88.240'  #dns服务器IP
reverse_net = '95.47'  #反向解析的网段
serial = int(datetime.now().strftime('%Y%m%d%H'))  #配置服务器解析时候的时间戳
host_records = {
    'www': '47.95.37.161',
    'mail': '47.95.245.175',
    'ms1': dns_server_ip
}  #正向解析,域名test.com

reverse_records = {
    '37.161': 'www.test.com',
    '245.175': 'mail.test.com',
}  #反向解析

def detect_os():
    #检测操作系统类型
    if os.path.exists('/etc/debian_version'):
        return 'debian'
    elif os.path.exists('/etc/redhat-release'):
        return 'redhat'
    else:
        print('未知系统')
        sys.exit(1)
def get_bind_paths():
    #根据操作系统返回bind的配置路径
    os_type = detect_os()
    if os_type == 'debian':
        return{
            'main_conf': '/etc/bind/named.conf',
            'local_conf': '/etc/bind/named.conf.local',
            'options_conf': '/etc/bind/named.conf.options',
            'zones_dir': '/etc/bind/zones',
            'zones_dir_perms': (0o755,'bind','bind'),
            'service': 'named',
            'named_group':'bind',
            'zone_file_owner':'bind:bind'
        }
    else:
        return {
            'main_conf': '/etc/named.conf',
            'local_conf': '/etc/named.conf',
            'options_conf': '/etc/named.conf',
            'zones_dir': '/var/named',
            'zones_dir_perms': (0o755, 'named', 'named'),
            'service': 'named',
            'named_group': 'named',
            'zone_file_owner': 'named:named'
        }

def run_cmd(cmd,capture_output=False,check=False):
    #执行shell命令并打印结果
    print(f'[执行]{cmd}')
    if capture_output:
        result = subprocess.run(cmd,shell=True,capture_output=True,text=True)
        return result.stdout.strip(),result.stderr.strip(),result.returncode
    else:
        result = subprocess.run(cmd,shell=True)
        return '','',result.returncode

def check_root():
    #检查是否以root权限运行，因为bind配置要求严格
    if os.geteuid() != 0:
        print('错误：请使用root权限运行此脚本')
        sys.exit(1)

def install_bind():
    #安装bind
    print('\n===安装bind===')
    if detect_os() == 'debian':
        run_cmd('apt update')
        run_cmd('apt install -y bind9 bind9utils bind9-doc dnsutils')
    elif detect_os() == 'redhat':
        run_cmd('yum makecache')
        run_cmd('yum install -y bind bind-utils')
    else:
        print('不支持的操作系统')
        sys.exit(1)

def backup_configs(paths):
    #备份原有配置文件
    print('\n===备份原有配置文件===')

    #备份主配置文件
    main_conf = paths['main_conf']
    if os.path.exists(main_conf):
        backup = f'{main_conf}.bak.{int(time.time())}'
        shutil.copy2(main_conf,backup)
        print(f'已备份{main_conf}到{backup}')

    #ubuntu系统还得备份local和options文件
    if detect_os() == 'debian':
        for conf_file in [paths['local_conf'],paths['options_conf']]:
            if os.path.exists(conf_file):
                backup = f'{conf_file}.bak.{int(time.time())}'
                shutil.copy2(conf_file,backup)
                print(f'已备份{conf_file}到{backup}')

def create_zone_files(paths):
    #创建正向和反向区域文件
    print('\n==创建区域文件==')
    zones_dir = paths['zones_dir']
    os_type = detect_os()

    #创建区域文件目录
    if not os.path.exists(zones_dir):
        os.makedirs(zones_dir)
        perms = paths['zones_dir_perms']
        os.chmod(zones_dir,perms[0])
        run_cmd(f'chown {perms[1]}:{perms[2]} {zones_dir}')
        print(f'创建区域文件目录:{zones_dir}')

    #创建正向解析文件
    if os_type == 'debian':
        forward_file = f'{zones_dir}/db.{domain_name}'
    else:
        forward_file = f'{zones_dir}/{domain_name}.zone'

    with open(forward_file,mode='w') as f:
        f.write(f'''$TTL  604800
@   IN    SOA   ns1.{domain_name}.  admin.{domain_name}. (
                        {serial}  ;serial
                        604800  ;refresh
                        86400   ;retry
                        2419200 ;expire
                        604800  ;negative cache ttl
                        )
@   IN    NS    ns1.{domain_name}.
@   IN    A     {dns_server_ip}
ns1 IN    A     {dns_server_ip}
''')

        #添加主机记录
        for name,ip in host_records.items():
            f.write(f'{name:<8} IN   A  {ip}\n')
        f.write(f'@   IN   MX 10  mail.{domain_name}.\n')
    #修改权限
    owner = paths['zone_file_owner']
    run_cmd(f'chown {owner} {forward_file}')
    os.chmod(forward_file,0o644)
    print(f'创建正向区域文件：{forward_file}')

    #创建反向解析文件
    if os_type == 'debian':
        reverse_file = (f"{zones_dir}/db.{reverse_net.replace('.','-')}")
    else:
        reverse_file = f"{zones_dir}/{reverse_net.replace('.','-')}.zone"

    with open(reverse_file,mode='w') as f:
        f.write(f'''$TTL  604800
@   IN    SOA   ns1.{domain_name}.  admin.{domain_name}. ({serial} 
                                604800
                                86400
                                2419200
                                604800 )
@   IN    NS    ns1.{domain_name}.
''')
        #添加RTP记录
        for last_octet,ptr_domain in reverse_records.items():
            f.write(f'{last_octet:<6} IN   PTR  {ptr_domain}.\n')
    run_cmd(f'chown {owner} {reverse_file}')
    os.chmod(reverse_file,0o644)
    print(f'创建反向区域文件:{reverse_file}')

    return forward_file,reverse_file

def configure_named_conf(paths,forward_file,reverse_file):
    #修改named配置文件(兼容两种系统)
    print('\n===配置 named.conf===')
    os_type = detect_os()
    if os_type == 'debian':
        local_conf = paths['local_conf']

        with open(local_conf,mode='w') as f:
            f.write(f'''
//正向解析区域
zone "{domain_name}" {{
    type master;
    file "{forward_file}";
    allow-update {{ none; }};
}};

//反向解析区域
zone "{reverse_net}.in-addr.arpa" {{
    type master;
    file "{reverse_file}";
    allow-update {{ none; }};
}};
                ''')

        #修改options文件    !
        options_file = paths['options_conf']
        with open(options_file,'r') as f:
            content = f.read()

        #检查并添加监听配置
        if 'listen-on { any; } ;' not in content:
            with open(options_file,'w') as f:
                f.write('\n//自定义配置\n')
                f.write('options { \n')
                f.write('directory "/var/cache/bind";\n')
                f.write('listen-on { any; } ;\n')
                f.write('listen-on-v6 { none; } ;\n')
                f.write('allow-query { any; } ;\n')
                f.write('dnssec-validation auto;\n')
                f.write('recursion yes;\n')
                f.write('};\n')
            print('已修改 named.conf.options')

    else:
        main_conf = paths['main_conf']  #rocky环境

        shutil.copy2(main_conf,f'{main_conf}.bak.{int(time.time())}')

        with open(main_conf,'r') as f:
            content = f.read()

        #检查区域配置是否已存在
        if f'zone "{domain_name}"' not in content:
            with open(main_conf,'a') as f:
                f.write(f'''
//自动添加的区域配置
zone '{domain_name}' IN {{
        type master;
        file "{forward_file}";
        allow-update {{ none; }};
    }};
    
zone '{reverse_net}.in-addr.arpa' IN {{
        type master;
        file "{reverse_file}";
        allow-update {{ none; }};
}};
''')
            #确保监听配置正确
            if 'listen-on port 53' in content:
                run_cmd(f"sed -i 's/listen-on port 53 \\{{.*\\}}/listen-on port 53 \\{{ any; \\}}/g' {main_conf}")
                run_cmd(f"sed -i 's/allow-query \\{{.*\\}}/allow-query \\{{ any; \\}}/g' {main_conf}")
            else:
                with open(main_conf,'r') as f:
                    lines = f.readlines()

                #在option块中添加
                in_options = False
                new_lines = []
                for line in lines:
                    new_lines.append(line)
                    if 'options {' in line:
                        in_options = True
                    if in_options and '};' in line and line.strip() == '};':
                        new_lines.insert(-1, 'listen-on port 53 { any; };\n')
                        new_lines.insert(-1, 'listen-on-v6 { none; } ;\n')
                        new_lines.insert(-1, 'allow-query { any; };\n')
                        new_lines.insert(-1, 'recursion yes;\n')
                        in_options = False  #防止匹配到非options的};

                with open(main_conf,'w') as f:
                    f.writelines(new_lines)
        print(f'已修改{main_conf}')

def check_config(paths,forward_file,reverse_file):
    '''检查配置文件语法'''
    print('\n===检查语法配置===')
    os_type = detect_os()

    #检查主配置
    ret = run_cmd("named-checkconf",capture_output=True)
    if ret[2] != 0:
        print(f'配置文件语法错误：\n{ret[1]}')
        return False

    # 检查正向区域
    cmd = f"named-checkzone {domain_name} {forward_file}"
    ret = run_cmd(cmd, capture_output=True)
    if ret[2] != 0:
        print(f"正向区域文件错误:\n{ret[1]}")
        return False
    else:
        print(f"正向区域检查通过: {ret[0]}")

    # 检查反向区域
    cmd = f"named-checkzone {reverse_net}.in-addr.arpa {reverse_file}"
    ret = run_cmd(cmd, capture_output=True)
    if ret[2] != 0:
        print(f"反向区域文件错误:\n{ret[1]}")
        return False
    else:
        print(f"反向区域检查通过: {ret[0]}")

    return True


def start_and_enable(paths):
    """启动并启用 BIND 服务"""
    print("\n=== 启动 BIND 服务 ===")
    service = paths["service"]

    # 对于 Rocky Linux，需要确保 SELinux 允许 named 写入（如果需要）
    if detect_os() == "redhat":
        run_cmd("setsebool -P named_write_master_zones 1", check=False)

    # 启动服务
    run_cmd(f"systemctl start {service}")
    run_cmd(f"systemctl enable {service}")

    # 检查状态
    stdout, stderr, ret = run_cmd(f"systemctl status {service} --no-pager -l", capture_output=True)
    if "active (running)" in stdout:
        print(" BIND 服务运行正常")
    else:
        print(" BIND 服务状态异常")
        print(stdout[:500])

    # 开放防火墙端口（如果防火墙在运行）
    run_cmd("firewall-cmd --permanent --add-service=dns", check=False)
    run_cmd("firewall-cmd --reload", check=False)
    run_cmd("ufw allow 53", check=False)


def verify_dns():
    """验证 DNS 解析"""
    print("\n=== 验证 DNS 解析 ===")
    time.sleep(3)  # 等待服务完全启动

    test_domains = [
        f"ns1.{domain_name}",
        f"www.{domain_name}",
        f"mail.{domain_name}",
        domain_name
    ]

    for domain in test_domains:
        cmd = f"dig +short {domain} @127.0.0.1"
        stdout, _, _ = run_cmd(cmd, capture_output=True)
        result = stdout.strip() if stdout else "无响应"
        print(f"查询 {domain:<20} -> {result}")

    # 反向测试
    print("\n反向查询测试:")
    for ip_part, ptr in reverse_records.items():
        full_ip = f"47.95.{ip_part}"
        cmd = f"dig +short -x {full_ip} @127.0.0.1"
        stdout, _, _ = run_cmd(cmd, capture_output=True)
        result = stdout.strip() if stdout else " 无响应"
        print(f"查询 {full_ip:<15} -> {result}")


def main():
    """主函数"""
    print("===== BIND DNS 自动部署脚本 (兼容 Ubuntu/Rocky) =====")
    check_root()

    # 检测系统并显示路径信息
    os_type = detect_os()
    paths = get_bind_paths()

    print(f"\n检测到系统: {'Ubuntu/Debian' if os_type == 'debian' else 'Rocky/CentOS/RHEL'}")
    print(f"BIND 主配置文件: {paths['main_conf']}")
    print(f"区域文件目录: {paths['zones_dir']}")

    print(f"\n 当前配置：域名 {domain_name}，IP {dns_server_ip}")
    confirm = input("是否继续部署？(y/n): ")
    if confirm.lower() != 'y':
        print("部署取消")
        sys.exit(0)

    install_bind()
    backup_configs(paths)
    forward_file, reverse_file = create_zone_files(paths)
    configure_named_conf(paths, forward_file, reverse_file)

    if check_config(paths, forward_file, reverse_file):
        start_and_enable(paths)
        verify_dns()

        print("\n=== 部署完成 ===")
        print(f"DNS 服务器已配置，可将客户端 DNS 指向 {dns_server_ip}")
        print("\n常用命令:")
        print("  查看日志: sudo journalctl -u named -f")
        print("  重启服务: sudo systemctl restart named")
        print("  测试解析: dig @127.0.0.1 www.example.com")

        if os_type == "redhat":
            print("\n  Rocky Linux 额外提示:")
            print("  1. 如有 SELinux 问题，运行: restorecon -Rv /var/named")
            print("  2. 检查防火墙: firewall-cmd --list-all")
    else:
        print("\n 配置检查失败，请检查错误信息")
        sys.exit(1)


if __name__ == "__main__":
    main()