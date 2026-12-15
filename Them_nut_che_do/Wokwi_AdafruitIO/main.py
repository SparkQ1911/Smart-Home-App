# Do an Lap trinh 2 - IoT: Nha thong minh - MicroPython tren ESP32 (Wokwi)
# Luong: App (Flutter) -> Server (Python) -> Cloud Adafruit IO (MQTT) -> ESP32 nay.
# ESP32 nghe lenh o cac feed "*-command", bao trang thai that o feed "*-state",
# gui nhiet do / do am len "sensor-temperature" va "sensor-humidity".
# 2 che do: TAY (nguoi dung bam tren app) va TUDONG (den xanh duong = den nha bep
# tu bat khi nhiet do vuot nguong, tu tat khi nguoi lai). O che do TUDONG van bam tay duoc.
# Doi che do tu app: lenh "TAY 30.0" hoac "TUDONG 28.5" (che do + nguong do C) gui vao
# feed "blue-command" (chung feed voi den nha bep vi Adafruit IO mien phi chi cho 10 feed).
# ESP32 bao lai che do dang chay o feed "blue-state", dang "TUDONG 28.5".
import network
import select
import time
import dht
from machine import Pin
from umqtt.simple import MQTTClient

# ---- DIEN 2 DONG NAY (lay trong Adafruit IO: nut "My Key") ----
AIO_USERNAME = "DIEN_TEN_TAI_KHOAN"
AIO_KEY = "DIEN_AIO_KEY"
# ----------------------------------------------------------------

WIFI_SSID = "Wokwi-GUEST"
WIFI_PASS = ""
MQTT_HOST = "io.adafruit.com"
MQTT_PORT = 1883
GOC = AIO_USERNAME + "/f/"
CLIENT_ID = "esp32-nhom29-wokwi-" + str(time.ticks_ms())

KEEPALIVE = 120     # giay (gio that) Adafruit IO cho phep bo im lang truoc khi cat
PING_MS = 5000      # cu bao nhieu ms (gio Wokwi) thi bao "con song" mot lan
CHE_DO = "TUDONG"   # "TAY" hoac "TUDONG"
NGUONG = 30.0       # do C: nong hon thi bat den nha bep

# Ten feed tren Adafruit IO -> chan GPIO (dung so do Wokwi: D19, D21, D22, D23)
THIET_BI = {
    "yellow": Pin(19, Pin.OUT, value=0),   # Den vang - phong khach
    "blue":   Pin(21, Pin.OUT, value=0),   # Den xanh duong - den nha bep (tu dong)
    "green":  Pin(22, Pin.OUT, value=0),   # Den xanh la - phong ngu
    "red":    Pin(23, Pin.OUT, value=0),   # Den do - phong tam
}
DEN_TU_DONG = "blue"
cam_bien = dht.DHT22(Pin(15))

client = None
nghe = None          # bo nghe: bao co tin moi tu cloud hay chua (de vong lap khong bi ket)
lan_doc_cuoi = time.ticks_ms() - 15000
lan_gui_cuoi = time.ticks_ms() - 1100
lan_ping_cuoi = time.ticks_ms()
so_lan_ping = 0
dang_nong = False   # lan doc truoc nhiet do co dang vuot nguong khong
BAT_DAU = time.ticks_ms()


def giay():
    # so giay tu luc bat bo mach, in o dau dong Serial de biet chuyen gi xay ra luc nao
    return "[%ds]" % (time.ticks_diff(time.ticks_ms(), BAT_DAU) // 1000)


def ket_noi_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print("Dang ket noi WiFi", end="")
        wlan.connect(WIFI_SSID, WIFI_PASS)
        while not wlan.isconnected():
            time.sleep(0.3)
            print(".", end="")
    print(" OK, IP:", wlan.ifconfig()[0])


def gui(feed, noi_dung):
    # Adafruit IO mien phi gioi han so lan gui moi phut: cach nhau it nhat 1,1 giay
    global lan_gui_cuoi
    cho = 1100 - time.ticks_diff(time.ticks_ms(), lan_gui_cuoi)
    if cho > 0:
        time.sleep_ms(cho)
    client.publish((GOC + feed).encode(), str(noi_dung).encode())
    lan_gui_cuoi = time.ticks_ms()


def dat_den(ten, bat):
    THIET_BI[ten].value(1 if bat else 0)
    trang_thai = "ON" if bat else "OFF"
    print(giay(), ten, "->", trang_thai)
    if client:
        gui(ten + "-state", trang_thai)


def bao_che_do():
    # bao che do va nguong dang chay ve server (qua feed blue-state)
    print(giay(), "Che do:", CHE_DO, "| nguong: %.1f C" % NGUONG)
    if client:
        gui(DEN_TU_DONG + "-state", "%s %.1f" % (CHE_DO, NGUONG))


def doi_che_do(nd):
    # nd vi du: "TUDONG 28.5", "TAY 30", "TUDONG"
    global CHE_DO, NGUONG, dang_nong, lan_doc_cuoi
    phan = nd.replace(",", ".").split()
    che_do_moi = phan[0]
    nguong_moi = NGUONG
    if len(phan) > 1:
        try:
            nguong_moi = float(phan[1])
        except ValueError:
            print(giay(), "Nguong khong hop le:", phan[1])
            return
        if nguong_moi < 0 or nguong_moi > 80:
            print(giay(), "Nguong phai tu 0 den 80 C")
            return
    if che_do_moi == "TUDONG" and CHE_DO != "TUDONG":
        dang_nong = False   # vua bat tu dong: xet lai tu dau
    CHE_DO = che_do_moi
    NGUONG = nguong_moi
    print(giay(), "Nhan lenh doi che do tu app")
    bao_che_do()
    lan_doc_cuoi = time.ticks_ms() - 15000   # doc cam bien ngay de ap dung luon


def nhan_tin(topic, msg):
    t = topic.decode()
    nd = msg.decode().strip().upper()
    if t == GOC + DEN_TU_DONG + "-command" and nd.split()[:1] in (["TAY"], ["TUDONG"]):
        doi_che_do(nd)
        return
    for ten in THIET_BI:
        if t == GOC + ten + "-command":
            if nd in ("ON", "OFF"):
                dat_den(ten, nd == "ON")
            return


def ket_noi_mqtt():
    c = MQTTClient(CLIENT_ID, MQTT_HOST, port=MQTT_PORT,
                   user=AIO_USERNAME, password=AIO_KEY, keepalive=KEEPALIVE)
    c.set_callback(nhan_tin)
    print(giay(), "Dang ket noi Adafruit IO... ", end="")
    c.connect()
    print("OK")
    for ten in THIET_BI:
        c.subscribe((GOC + ten + "-command").encode())
    print("Da nghe lenh o:", GOC + "*-command")
    print(giay(), "Cai dat dang chay: keepalive=%d, ping moi %d ms, co nut che do" % (KEEPALIVE, PING_MS))
    return c


def doc_cam_bien_va_tu_dong():
    global dang_nong
    try:
        cam_bien.measure()
        t = cam_bien.temperature()
        h = cam_bien.humidity()
    except OSError:
        print("Khong doc duoc DHT22")
        return
    gui("sensor-temperature", "%.1f" % t)
    gui("sensor-humidity", "%.1f" % h)
    print(giay(), "Cam bien: %.1f C, %.1f %% | %s %.1f | da ping %d lan" % (t, h, CHE_DO, NGUONG, so_lan_ping))
    gui(DEN_TU_DONG + "-state", "%s %.1f" % (CHE_DO, NGUONG))   # nhac lai che do cho server
    if CHE_DO != "TUDONG":
        return
    # Chi bat/tat khi nhiet do vua vuot qua nguong, nen nguoi dung van bam tay duoc
    if t > NGUONG and not dang_nong:
        dang_nong = True
        print("TUDONG: nong hon", NGUONG, "C -> bat den nha bep")
        dat_den(DEN_TU_DONG, True)
    elif t < NGUONG - 1 and dang_nong:
        dang_nong = False
        print("TUDONG: mat lai -> tat den nha bep")
        dat_den(DEN_TU_DONG, False)


if AIO_USERNAME.startswith("DIEN_") or AIO_KEY.startswith("DIEN_"):
    print("Chua dien AIO_USERNAME va AIO_KEY o dau file main.py")
    while True:
        time.sleep(1)

ket_noi_wifi()
while True:
    try:
        if client is None:
            client = ket_noi_mqtt()
            nghe = select.poll()
            nghe.register(client.sock, select.POLLIN)
            lan_ping_cuoi = time.ticks_ms()
            for ten in THIET_BI:      # bao trang thai ban dau cho server biet
                dat_den(ten, THIET_BI[ten].value() == 1)
            bao_che_do()
        # Chi doc khi cloud that su co gui tin, de vong lap khong bi ket cho
        if nghe.poll(0):
            client.wait_msg()
        # Cu PING_MS bao "con song" de Adafruit IO khong cat ket noi.
        # (Wokwi co the chay cham hon dong ho that nhieu lan, ma Adafruit IO tinh gio that.)
        if time.ticks_diff(time.ticks_ms(), lan_ping_cuoi) > PING_MS:
            lan_ping_cuoi = time.ticks_ms()
            client.ping()
            so_lan_ping += 1
        if time.ticks_diff(time.ticks_ms(), lan_doc_cuoi) > 15000:
            lan_doc_cuoi = time.ticks_ms()
            doc_cam_bien_va_tu_dong()
        time.sleep(0.1)
    except Exception as e:
        print(giay(), "Mat ket noi:", e, "- thu lai sau 5s")
        client = None
        time.sleep(5)
        ket_noi_wifi()
