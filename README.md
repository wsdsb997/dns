# BIND9 DNS 服务器自动部署脚本

一键部署 BIND9 DNS 服务器，支持正向解析和反向解析，自动适配 Ubuntu/Debian 和 CentOS/RHEL 系统。

## 功能特性

- **自动检测操作系统**：支持 Ubuntu/Debian（apt）和 CentOS/RHEL（yum）
- **一键安装 BIND9**：自动安装 bind 及管理工具
- **配置文件备份**：部署前自动备份原有配置文件（带时间戳）
- **正向/反向区域配置**：根据预定义的主机记录和反向记录自动生成区域文件
- **防火墙自动放行**：检测 `firewalld` 或 `ufw` 并开放 DNS 端口（53）
- **语法检查**：执行 `named-checkconf` 和 `named-checkzone` 验证配置
- **解析验证**：部署后自动查询测试域名和反向 IP，验证解析结果
- **SELinux 适配**：对 Rocky/CentOS 自动设置 `named_write_master_zones` 布尔值

## 系统要求

| 项目        | 要求                                                    |
| :---------- | :------------------------------------------------------ |
| 操作系统    | Ubuntu 18.04+ / Debian 10+ / CentOS 7+ / Rocky Linux 8+ |
| Python 版本 | 3.6 或更高                                              |
| 权限        | root 用户（或 sudo 运行）                               |
| 网络        | 需能访问系统软件源                                      |

## 快速开始

### 1. 下载脚本

bash

```
git clone https://github.com/yourusername/dns-bind-deploy.git
cd dns-bind-deploy
chmod +x dns_bind.py
```



### 2. 编辑配置（重要）

使用文本编辑器打开 `dns_bind.py`，修改文件开头的配置区域：

python

```
domain_name = 'test.com'           # 主域名
dns_server_ip = '121.89.88.240'    # 本DNS服务器公网IP
reverse_net = '95.47'              # 反向解析网段（例如IP前两段）
host_records = {                   # 正向解析记录
    'www': '47.95.37.161',
    'mail': '47.95.245.175',
    'ms1': dns_server_ip
}
reverse_records = {                # 反向PTR记录（最后一段 -> 域名）
    '37.161': 'www.test.com',
    '245.175': 'mail.test.com',
}
```



- `serial` 会自动生成为 `YYYYMMDDHH` 格式的时间戳，每次修改区域文件后应递增
- `reverse_net` 用于构建反向区域文件，例如 IP `47.95.37.161` 应填写 `95.47`

### 3. 以 root 身份运行

bash

```
sudo python3 dns_bind.py
```



脚本执行过程会显示每一步的操作日志，并请求确认继续。

## 执行流程

1. **系统检测**：判断是 Debian 系还是 RedHat 系
2. **安装 BIND**：通过 `apt` 或 `yum` 安装 bind 和 dnsutils
3. **备份配置**：备份 `/etc/bind/named.conf` 或 `/etc/named.conf` 等文件
4. **创建区域目录和区域文件**：
   - 正向文件：`/etc/bind/zones/db.test.com`（Debian）或 `/var/named/test.com.zone`（RedHat）
   - 反向文件：`/etc/bind/zones/db.95-47` 或 `/var/named/95-47.zone`
5. **修改 named 配置**：在适当位置插入 zone 定义和监听选项
6. **语法检查**：确保配置无误
7. **启动服务并设置开机自启**：`systemctl enable named && systemctl start named`
8. **开放防火墙**：`firewall-cmd --add-service=dns` 或 `ufw allow 53`
9. **验证解析**：查询预设的 A 记录和 PTR 记录

## 配置文件说明

### 正向区域文件内容示例（`db.test.com`）

bind

```
$TTL  604800
@   IN    SOA   ns1.test.com.  admin.test.com. (
                        2025060812  ;serial
                        604800      ;refresh
                        86400       ;retry
                        2419200     ;expire
                        604800      ;negative cache ttl
                        )
@   IN    NS    ns1.test.com.
@   IN    A     121.89.88.240
ns1 IN    A     121.89.88.240
www  IN    A     47.95.37.161
mail IN    A     47.95.245.175
@   IN    MX    10 mail.test.com.
```



### 反向区域文件内容示例（`db.95-47`）

bind

```
$TTL  604800
@   IN    SOA   ns1.test.com.  admin.test.com. (2025060812 604800 86400 2419200 604800)
@   IN    NS    ns1.test.com.
37.161 IN   PTR   www.test.com.
245.175 IN  PTR   mail.test.com.
```



### 系统配置文件差异

| 配置项       | Ubuntu/Debian          | CentOS/Rocky      |
| :----------- | :--------------------- | :---------------- |
| 主配置文件   | `/etc/bind/named.conf` | `/etc/named.conf` |
| 区域文件目录 | `/etc/bind/zones`      | `/var/named`      |
| 区域文件属主 | `bind:bind`            | `named:named`     |
| 服务名       | `named`                | `named`           |

## 验证 DNS 服务

部署完成后，脚本会自动执行验证。也可以手动检查：

### 检查服务状态

bash

```
systemctl status named
```



### 测试正向解析

bash

```
dig @127.0.0.1 www.test.com
dig @127.0.0.1 mail.test.com
```



### 测试反向解析

bash

```
dig @127.0.0.1 -x 47.95.37.161
dig @127.0.0.1 -x 47.95.245.175
```



### 查询域名服务器

bash

```
nslookup test.com 127.0.0.1
```



## 故障排查

### 1. BIND 服务启动失败

查看详细日志：

bash

```
journalctl -u named -f -n 50
named-checkconf -z   # 检查所有区域配置
```



常见原因：

- 区域文件语法错误（检查 serial 格式、括号匹配）
- 文件权限不正确（区域文件需为 `named:named` 或 `bind:bind`，权限 644）
- 端口 53 被占用（`netstat -tulnp | grep :53`）

### 2. 解析无响应或超时

- 确认防火墙已放行：`firewall-cmd --list-all` 或 `ufw status`
- 确认 `listen-on { any; };` 已正确配置
- 检查 SELinux（RedHat 系）：`getenforce`；临时关闭 `setenforce 0` 测试
- 查看 named 是否监听正确地址：`ss -tulnp | grep named`

### 3. 反向解析不生效

- 确保反向区域名称正确：`95.47.in-addr.arpa`（IP 前两段倒序）
- 检查 PTR 记录中域名末尾是否带点 `.`

### 4. 脚本执行时权限错误

必须以 root 身份运行，或使用 `sudo`。

## 自定义扩展

修改配置变量后重新运行脚本即可。若需要添加更多主机记录，编辑 `host_records` 字典：

python

```shell
host_records = {
    'www': '47.95.37.161',
    'mail': '47.95.245.175',
    'ftp': '47.95.37.162',   # 新增
}
```



添加更多反向记录时，注意 `reverse_records` 的 key 是 IP 的最后一段，value 为完整域名（不带末尾点的字符串亦可，脚本会自动补点）。

## 注意事项

- **不要在生产环境直接使用示例域名**，请替换为你自己的域名和 IP
- **serial** 每次修改区域文件后必须递增，否则从服务器不会更新
- 本脚本仅配置为 **master** DNS，未配置 slave；如需主从架构请额外配置
- 若系统启用了 SELinux（Enforcing 模式），可能需要额外策略：`restorecon -Rv /var/named`

## 常用维护命令

bash

```shell
# 重启服务
systemctl restart named

# 重新加载配置（不中断服务）
rndc reload

# 查看统计信息
rndc stats

# 从日志中监控查询
journalctl -u named -f
```



## 卸载

bash

```shell
# 停止服务
systemctl stop named

# 根据系统移除软件包
# Ubuntu/Debian
apt remove --purge bind9 bind9utils

# CentOS/Rocky
yum remove bind bind-utils
```