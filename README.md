# ETA USB Kaydedici (Windows)

![ETA USB Kaydedici (Windows) v2.0 — ETAP 3.0 Uyumlu](assets/tanitim.png)

Pardus ETAP kullanılan etkileşimli tahtalarda USB bellekle oturum açmak için kullanılan **ETA USB Kaydedici'nin Windows sürümü**.

**USB anahtarınızı Windows bilgisayardan da hazırlayabilirsiniz.**

## Neden geliştirildi?

Pardus ETAP'taki orijinal **ETA USB Kaydedici** yalnızca Pardus kurulu bilgisayarlarda çalışıyor.

Bu nedenle Windows kullanan öğretmenler USB anahtarlarını kendi bilgisayarlarından hazırlayamıyordu.

Bu uygulama, aynı işlemi Windows üzerinden yapabilmek için geliştirildi. EBA hesabınıza bağlanarak USB belleğinizi hesabınızla eşleştirir ve etkileşimli tahtada kullanılabilecek bir USB anahtarına dönüştürür.

Tahta açısından oluşan sonuç Pardus sürümüyle aynıdır.

---

## Ne yapar?

- **EBA ile Eşleştir (Yeni ETAP 3.0 Sistemi)**
  Takılı USB belleğin bölüm UUID'sini, donanım seri numarasını (`iSerial`), marka, ad ve kapasite bilgilerini okuyarak resmi EBA eşleştirme sayfasını (`https://usb-register.eba.gov.tr/`) varsayılan tarayıcınızda açar. USB içine artık `.credentials` dosyası veya parola yazılmaz; tüm eşleştirme ve yönetim sunucu üzerinde yapılır.

- **Kayıtlı USB'lerim (Yönet / Eşleştirmeyi Kaldır)**
  USB belleğiniz takılı olmasa bile üst bardaki **Kayıtlı USB'lerim** düğmesiyle EBA üzerindeki kayıtlı USB'lerinizi görüntüleyebilir veya kaybolan USB'nin eşleştirmesini kaldırabilirsiniz.

- **USB Belleği Doğrula (ETAP 3.0 / `eta-usb-login 0.6.1` Uyumlu)**
  USB belleğin UUID ve donanım seri numarasını (`iSerial`) doğrudan `https://usb-register.eba.gov.tr/api/usb-login` üzerinden tahta gibi sorgular; belleğin kayıtlı olup olmadığını, seri uyuşmazlığı bulunup bulunmadığını ve sahibini gösterir.

- **USB Virüs Temizle**
  USB bellekteki kısayol virüslerini, bilinen zararlıları ve bunların bıraktığı kalıntıları temizler.

- **Bilgisayarı Temizle**
  USB belleklere yeniden bulaşmaya neden olabilecek zararlı dosyaları, çalışan süreçleri ve kalıcılık kayıtlarını kontrol edip temizler.

- **Okul Tahtalarına OTP (PIN) Tanımla (Sungur Entegrasyonu)**
  USB bellek taşımaya gerek kalmadan, telefonunuzdaki dinamik (30 saniyede bir yenilenen) 6 haneli OTP kodu ile akıllı tahtalarda oturum açmanızı sağlar. Yerel okul sunucusu (Sungur) üzerinden okuldaki tüm tahtalara tek tıkla güvenle dağıtılır.

---

## Gerekenler

- Windows 10 veya Windows 11, 64 bit
- İnternet bağlantısı ve güncel bir web tarayıcısı
- Bölümlendirilmiş (MBR/GPT) **FAT32**, **exFAT** veya **NTFS** biçiminde USB bellek veya USB SSD/HDD/NVMe
- EBA öğretmen hesabı

EBA'ya e-Devlet veya MEBBİS üzerinden giriş yapabilirsiniz.

> ⚠️ ISO yazdırılmış kurulum bellekleri ve Ventoy kullanılan CD/UDF medyaları desteklenmez.
>
> Dahili sabit diskler (`C:` vb.) listelenmez.
>
> Yeni ETAP 3.0 sisteminde USB belleğe hiçbir dosya (`.credentials`) yazılmaz; salt okunur belleklerin bile UUID ve donanım seri numarası okunabilir.

---

# Video Rehberler

ETAP 3.0 USB anahtar eşleştirme adımlarını, EBA mobil karekod doğrulamasını ve *"Bu USB başka bir hesapta kayıtlı"* uyarısının çözümünü aşağıdaki iki videodan izleyebilirsiniz:

| Windows'tan USB Anahtar Hazırlama (v2.0) | Akıllı Tahtadan (Pardus ETAP 3.0) Kurulum |
|---|---|
| [![Windows'tan ETAP 3.0 USB Anahtar Nasıl Hazırlanır?](https://img.youtube.com/vi/PT-Xs-oyGew/maxresdefault.jpg)](https://youtu.be/PT-Xs-oyGew) | [![Pardus ETAP 3.0 USB Anahtar Nasıl Yapılır?](https://img.youtube.com/vi/gQODhoSozEk/maxresdefault.jpg)](https://youtu.be/gQODhoSozEk) |
| [YouTube'da İzle (02:14)](https://youtu.be/PT-Xs-oyGew) — Kurulumsuz tek EXE, NTFS/NVMe desteği, `USB Belleği Doğrula` ve `Kayıtlı USB'lerim` | [YouTube'da İzle (01:54)](https://youtu.be/gQODhoSozEk) — Pardus menüsünden `ETA USB Kayıt`, 10 USB hakkı ve biçimlendirme çözümü |

- **Yazılı Kurulum Rehberi ve Sürüm İncelemesi:** [ademyuce.tr — ETA USB Kaydedici (Windows) v2.0](https://ademyuce.tr/uygulamalar/eta-usb-kaydedici-windows-v2-etap-3/)
- **Doğrudan Windows EXE İndir (Son Sürüm):** [ETA-USB-Kaydedici.exe](https://github.com/adeministratorr/eta-usb-kaydedici-windows/releases/latest/download/ETA-USB-Kaydedici.exe)

---

# Kullanım

## 1. USB belleği EBA ile eşleştirme

1. Programı açın ve USB belleğinizi bilgisayara takın.

   Bellek takıldığında otomatik olarak algılanır ve **Marka / Ad**, **Kapasite**, **Seri No (`iSerial`)** ve **UUID** bilgileri ekranda görünür. Birden fazla USB takılıysa üstteki listeden seçebilirsiniz.

2. **EBA ile Eşleştir** düğmesine basın.

   İsterseniz **Kopyala** düğmesiyle kayıt bağlantısını panoya kopyalayıp dilediğiniz tarayıcıya yapıştırabilirsiniz.

3. Varsayılan tarayıcınızda açılan **`https://usb-register.eba.gov.tr/`** sayfasında EBA hesabınızla giriş yapıp eşleştirmeyi onaylayın.

4. Eşleştirme tamamlandığında USB belleğiniz etkileşimli tahtalarda kullanıma hazırdır.

> 🔑 **USB içine dosya yazılmaz ve parola belirlemeniz gerekmez.**
>
> Yeni ETAP 3.0 sisteminde tahta yalnızca USB belleğin bölüm UUID'si ve donanım seri numarasını (`iSerial`) sunucudan doğrular. Bu nedenle başka bir USB'ye dosya kopyalayarak klonlama yapılamaz ve virüsler kayıt dosyasını silemez.

---

## 2. Tahtada kullanma

1. Etkileşimli tahta **giriş ekranındayken** USB belleğinizi takın.

   Oturumunuz otomatik olarak açılır.

2. İşiniz bittiğinde USB belleği çıkarın.

   Oturum otomatik olarak kapanır.

---

## 3. USB kaydını silme (Eşleştirmeyi kaldırma)

1. Programın üst çubuğundaki **Kayıtlı USB'lerim** düğmesine basın (veya tarayıcınızda `https://usb-register.eba.gov.tr/` adresini açın).

2. EBA hesabınızla giriş yapın.

3. **Kayıtlı USB'lerim** bölümünden kaldırmak istediğiniz USB belleğin eşleştirmesini silin.

USB bellek yanınızda olmasa bile bu yöntemle kaybolan USB'nin yetkisini anında iptal edebilirsiniz.

---

## 4. USB belleği doğrulama

USB belleğinizin ETAP 3.0 tahtasında çalışıp çalışmayacağından emin olmak için **USB Belleği Doğrula** düğmesini kullanabilirsiniz.

Program tahtadaki `eta-usb-login 0.6.1` ile aynı kontrolleri yapar:

- Geçerli bir bölüm UUID'si okunabiliyor mu?
- Donanım seri numarası (`iSerial`) okunabiliyor mu?
- Disk bölümlendirilmiş mi (MBR/GPT)?
- `https://usb-register.eba.gov.tr/api/usb-login` sunucusu bu USB + seri numarası çiftini kayıtlı ve uyumlu görüyor mu?

Kontrol tamamlandığında USB belleğin sahibini, kurumunu ve yapılan kontrollerin sonuçlarını görebilirsiniz.

Tüm kontroller **✓** olarak görünüyorsa USB bellek tahtada çalışmaya hazırdır.

---

## 5. Okul tahtalarına OTP (PIN) tanımlama (Sungur Entegrasyonu)

### ❓ Bu özellik nedir ve ne işe yarar?
Akıllı tahtalarda oturum açmak için USB bellek taşımak istemiyorsanız, USB'nizi unuttuysanız veya virüs bulaşma riskinden tamamen kurtulmak istiyorsanız **Dinamik OTP (PIN)** özelliğini kullanabilirsiniz.

Bu özellik sayesinde:
* **USB Taşımaya Son:** Sadece akıllı telefonunuzu kullanarak tahtayı saniyeler içinde açabilirsiniz.
* **Sabit Şifre Yok:** Güvenliğiniz için sabit şifre kullanılmaz. Telefonunuzdaki kimlik doğrulayıcı uygulama (Google Authenticator vb.) **her 30 saniyede bir değişen tek kullanımlık 6 haneli kod** üretir.
* **Tüm Sınıflar Tek Tıkla:** Okulunuzdaki yerel **Sungur Sunucusu** sayesinde sınıfları tek tek gezmenize gerek kalmaz; anahtarınız okuldaki tüm akıllı tahtalara tek tıkla otomatik olarak tanımlanır.

---

### ⚠️ "Okul Tahtalarına OTP (PIN) Tanımla" Düğmesi Neden Pasif (Tıklanamaz)?
Program ana ekranında bu düğme **yalnızca bilgisayarınız okulun yerel ağına bağlıysa ve Sungur sunucusuna erişebiliyorsa aktifleşir**.

* **Evde veya okul dışındaysanız:** Düğme pasif kalır ve altında `○ Sungur bulunamadı (Bu özellik yalnızca okul yerel ağında kullanılabilir)` uyarısı görünür. Çünkü tahtalara erişim sağlayan Sungur sunucusu sadece okulun yerel ağında çalışır.
* **Okul ağındaysanız (Tahta ağı / Okul Wi-Fi):** Program otomatik olarak Sungur'u algılar, yeşil `● Okul ağı aktif — Sungur sunucusuna bağlandı` rozeti çıkar ve düğme tıklanabilir hale gelir.

---

### 📱 Adım Adım Kurulum ve Kullanım Rehberi

#### 1. Adım: Başlatma ve EBA Girişi
1. Bilgisayarınız okul ağına bağlıyken programı açın ve **🔑 Okul Tahtalarına OTP (PIN) Tanımla (Sungur)** düğmesine basın.
2. Açılan pencereden EBA hesabınıza (e-Devlet veya MEBBİS ile) giriş yapın.
3. EBA'daki adınız, kullanıcı adınız ve EBA ID'niz otomatik olarak ekrana gelecektir.

#### 2. Adım: Telefonunuza Tanımlama (QR Kod)
1. Telefonunuza ücretsiz bir TOTP uygulaması yükleyin (Örn: **Google Authenticator**, **FreeOTP**, **Microsoft Authenticator**).
2. Uygulamayı açıp **+ (Hesap Ekle)** düğmesine basın ve **QR Kodunu Tara** seçeneğini seçin.
3. Bilgisayar ekranındaki karekodu kameranızla okutun.
4. Artık telefonunuzda okul tahtaları için 30 saniyede bir yenilenen 6 haneli kod üretilmeye başlayacaktır!

#### 3. Adım: Tahtalara Dağıtma
1. Ekrandaki **Sungur Sunucu** alanında okul yöneticinizin verdiği sunucu adresi (varsayılan: `http://etap-sungur.local:8080`) ve **Yönetici Parolası (Token)** yer alır.
2. **🔌 Bağlantıyı Test Et** düğmesine basarak Sungur'un kaç tahtayla iletişimde olduğunu kontrol edin.
3. İsterseniz **🔍 Tahtaları Test Et (Dry-Run)** ile tahtaların durumunu önceden görün.
4. **🚀 Okuldaki Tüm Tahtalara Dağıt** düğmesine basın.
5. Sungur saniyeler içinde okuldaki tüm tahtaların `/etc/otp-secrets.json` kütüğüne anahtarınızı güvenle işler ve işlem sonucunu tahta tahta ekranda raporlar.

#### 4. Adım: Tahtada Oturum Açma
* Herhangi bir sınıftaki akıllı tahtanın giriş ekranına gidin.
* Kullanıcı adı kısmına adınızı (`adem.yuce` vb.) yazın.
* Şifre alanına telefonunuzdaki **Google Authenticator uygulamasında o an görünen 6 haneli kodu** yazıp Enter'a basın.
* Oturumunuz anında açılır!

---

### 💡 Sıkça Sorulan Sorular (SSS)

**S: İnternet kesilirse tahtada OTP ile oturum açabilir miyim?**  
**C:** Evet! TOTP (RFC 6238) matematiksel bir saat algoritmasıdır. Tahtanın ve telefonunuzun saati doğru olduğu sürece internet bağlantısına ihtiyaç duymadan çalışır.

**S: Tahtadaki masaüstüm, ev dizinim veya dosyalarım silinir mi?**  
**C:** Kesinlikle hayır! Sistem EBA ID'niz üzerinden tahtadaki mevcut hesabınızı bulur ve korur. Yalnızca kilit dosyasına yetkiniz eklenir.

**S: Eski USB belleğim çalışmaya devam eder mi?**  
**C:** Evet! USB anahtarınız ve OTP yöntemini aynı anda kullanabilirsiniz. İster USB takın, ister telefonunuzdaki kodu yazın.

**S: Başka bir öğretmenin PIN yetkisi silinir mi?**  
**C:** Hayır. Sungur sunucusu atomik birleştirme (merge) ve SHA-256 mühürleme tekniği kullanır. Yeni eklenen öğretmenler mevcut öğretmen listesine eklenir, kimsenin anahtarı ezilmez.

**S: Telefonumu değiştirirsem ne yapmalıyım?**  
**C:** Yeni telefonunuzla bu programa tekrar girip EBA doğrulaması yapın, **Yeni Anahtar** düğmesine basıp yeni QR kodu okutun ve tekrar **Tüm Tahtalara Dağıt** deyin. Eski kodunuz geçersiz olur, yenisi aktifleşir.

---

# Virüs ve zararlı yazılım temizleme

USB belleklerde görülen kısayol virüsleri ve benzeri zararlı yazılımlar dosya ve klasörlerinizi gizleyebilir, sahte kısayollar oluşturabilir veya dosyalarınızı başka klasörlere taşıyabilir.

`Musallat.exe`, `Özel Dosyalar.exe` ve sahte `.lnk` dosyaları bu tür zararlılara örnektir.

Bu zararlılar ETA USB Kaydedici tarafından oluşturulan kayıt dosyasını da başka bir klasöre taşıyabilir. Kayıt dosyası USB belleğin kök dizininde bulunmazsa bellek tahtada çalışmaz.

Programda bunun için iki ayrı temizleme aracı bulunur.

## USB Virüs Temizle

**USB Virüs Temizle**, USB bellekte sık karşılaşılan zararlıların bıraktığı dosya ve değişiklikleri kontrol eder.

Temizlik sırasında klasik olarak kullanılan:

```bat
del *.lnk
```

ve

```bat
attrib -h -r -s /s /d
```

işlemleri uygulanır ve ek kontroller yapılır.

Program:

- USB belleğin kök dizinindeki tüm kısayolları (`.lnk`),
- `autorun.inf` dosyasını,
- `Musallat.exe` gibi bilinen zararlıları,
- kök dizindeki şüpheli çalıştırılabilir uzantıları (`.scr`, `.pif`, `.com`, `.bat`, `.vbs`, `.js` ile `.ini`, `.bak`, `.bin`)

kontrol eder.

Silinecek dosyalar kullanıcıya gösterilir ve işlem **onay alındıktan sonra** gerçekleştirilir.

`thumbs.db`, `.DS_Store` ve macOS artıkları (`._*`) korunur, taramada yok sayılır. Kök dizindeki `desktop.ini` dahil `.ini` uzantılı dosyalar şüpheli sayılır ve onayınızla silinir.

Zararlı tarafından gizlenen dosya ve klasörlerin gizli, salt okunur ve sistem özellikleri kaldırılarak yeniden görünür hâle getirilir. Bu işlem alt klasörleri de kapsar.

Dosyalar isimsiz bir klasöre (Alt+0160 boşluk karakteri vb.) veya sürücü etiketiyle aynı isimli bir klasöre (örn. KINGSTON) taşınmışsa temizleme bitince bu klasörün içindekiler USB belleğin kök dizinine geri taşınır. Boş kalan zulalama klasörü silinir.

Eski ETAP 2.x sürümlerinden kalan taşınmış `.credentials` dosyası varsa yine USB belleğin kök dizinine iade edilir (yeni ETAP 3.0 sisteminde bu dosya kullanılmaz).

Programın tanımadığı `.exe` dosyaları otomatik olarak silinmez; yalnızca listelenir.

---

## Bilgisayarı Temizle

USB belleği temizlemek tek başına yeterli olmayabilir.

Zararlı yazılım bilgisayarda çalışmaya devam ediyorsa temizlenen USB bellek bilgisayara yeniden takıldığında tekrar enfekte olabilir.

**Bilgisayarı Temizle** seçeneği bu nedenle zararlının bilgisayarda kullandığı dosyaları, çalışan süreçleri ve kalıcılık noktalarını kontrol eder.

Program şu alanları denetler:

- `%TEMP%` içindeki `.vbs` dosyaları
- `tmp*.tmp.exe` biçimindeki dosyalar
- `Musallat.exe`
- Başlangıç klasöründeki `.vbs` kalıntıları
- HKCU Run kayıtları
- Rastgele adlarla oluşturulmuş başlangıç girdileri
- `MusaLLat.exe` kayıtları
- `wscript` çalıştıran şüpheli girdiler
- Görev Yöneticisi ve Kayıt Defteri için oluşturulmuş kısıtlamalar
- Çalışan zararlı süreçler

Şüpheli komut satırıyla çalışan `wscript` süreçleri de kontrol edilir.

Bazı zararlı yazılımlar kendilerini sistem dosyası gibi göstermek için `wuauclt`, `rundll32` veya `TrustedInstaller` gibi adlar kullanabilir.

Bu tür durumlarda yalnızca işlem adına bakılmaz; dosyanın çalıştığı gerçek konum da kontrol edilir.

Zararlı bir süreç tespit edildiğinde önce çalışan süreç sonlandırılır, ardından ilgili dosya ve kayıtlar silinir.

Makine geneli kalıcılık noktaları (HKLM Run, tüm kullanıcıların Başlangıç klasörü) de denetlenir. Bunların silinmesi yönetici yetkisi gerektirir.

Temizlik tamamlandıktan sonra bilgisayarınızı yeniden başlatın.

Ardından Windows Defender ile **Tam Tarama** yapmanız önerilir.

USB belleği temizledikten sonra **USB Belleği Doğrula** ile ETAP 3.0 kayıt durumunu kontrol edebilirsiniz.

---

# Çalışmazsa ne yapmalı?

| Gördüğünüz mesaj | Anlamı ve çözümü |
|---|---|
| USB Bellek Takın | USB bellek takılı değil. Belleği takın; otomatik algılanmazsa **Yenile** düğmesine basın. |
| Geçerli bir dosya sistemi UUID'si bulunamadı | Bellek biçimlendirilmemiş (RAW) veya desteklenmeyen yapıda. **FAT32**, **exFAT** veya bölümlendirilmiş (MBR/GPT) **NTFS** olarak biçimlendirin. |
| USB bellek okunamadı | Belleği çıkarıp başka bir USB portuna takarak tekrar deneyin. Sorun sürerse Windows Disk Yönetimi'nden sürücü harfi ve bölüm durumunu kontrol edin. |
| ISO yazdırılmış medya desteklenmez | Kurulum USB'si (CDFS/UDF) kullanılamaz. Standart bir USB bellek kullanın. |
| Disk bölümsüz (superfloppy) görünüyor | ETAP 3.0 tahtaları yalnızca bölümlendirilmiş (MBR/GPT) USB bellekleri algılar. Diski standart bir bölüm tablosuyla biçimlendirin. |
| Tarayıcı açılamadı | **Kopyala** düğmesiyle kayıt bağlantısını kopyalayıp Chrome/Edge adres çubuğuna yapıştırın. |
| Bu USB bellek EBA'da kayıtlı değil | **EBA ile Eşleştir** düğmesine basarak açılan `usb-register.eba.gov.tr` sayfasında eşleştirmeyi tamamlayın. |
| USB seri numarası eşleşmiyor (`serial_mismatch`) | Donanım seri numarası (`iSerial`) sunucudaki kayıtla uyuşmuyor. USB'yi yeniden eşleştirin. |
| EBA'ya ulaşılamadı | İnternet bağlantısını, bilgisayarın tarih-saatini ve güvenlik duvarını kontrol edip tekrar deneyin. |

---

# Güvenlik

Yeni ETAP 3.0 mimarisinde **USB belleğe hiçbir parola, karma (hash) veya `.credentials` dosyası yazılmaz**. EBA ve e-Devlet girişi doğrudan tarayıcınız üzerinden resmi `https://usb-register.eba.gov.tr/` adresinde gerçekleştirilir; program parolanızı görmez ve saklamaz.

Akıllı tahta yalnızca USB belleğin bölüm **UUID**'si ve donanım seri numarasını (**`iSerial`**) sunucudan doğrular. Bu sayede dosya kopyalayarak klonlama yapılamaz ve USB virüsleri kaydınızı bozamaz.

USB belleğinizi kaybederseniz bellek yanınızda olmasa bile üst çubuktaki **Kayıtlı USB'lerim** düğmesiyle EBA'daki eşleştirmeyi anında kaldırabilirsiniz.

Program normal kullanımda **yönetici yetkisi (UAC) istemeden** açılır. Yalnızca **Bilgisayarı Temizle** sırasında makine geneli kalıcılık noktaları (HKLM Run, tüm kullanıcıların Başlangıç klasörü) tespit edilirse isteğe bağlı yönetici onayı ister; onay vermezseniz bu alanlar salt okunur listelenir.

---

# Windows güvenliği: SmartScreen ve Defender

Programı ilk kez çalıştırdığınızda Windows **Bilinmeyen yayımcı** uyarısı gösterebilir.

Bu durumda:

**Ek bilgi → Yine de çalıştır**

seçeneğini kullanabilirsiniz.

Bu, dijital olarak imzalanmamış uygulamalarda görülebilen standart SmartScreen uyarısıdır.

Programın zararlı temizleme özellikleri dosya silme, çalışan süreçleri sonlandırma ve Kayıt Defteri üzerinde değişiklik yapma gibi işlemler gerçekleştirir.

Antivirüs yazılımları bu tür davranışları zaman zaman şüpheli olarak değerlendirebilir.

Uygulamada bu nedenle şu önlemler uygulanır:

- Derleme tek dosya (`onefile`) olarak hazırlanır (Qt6 DLL'leri CFG korumalı olduğundan UPX etkisizdir, bu yüzden UPX kullanılmaz).
- EXE dosyasına ürün, sürüm ve yayımcı bilgileri eklenir (`version_info.txt`).
- Dosya silme ve kaldırma işlemleri kullanıcı onayıyla yapılır.
- Program kendiliğinden dosya silmez.
- Kaynak kodu açıktır.
- İstenirse program doğrudan kaynak kodundan çalıştırılabilir:

```bat
python src\main.py
```

Yanlış pozitif tespit durumunda dosya Microsoft'a inceleme için gönderilebilir:

<https://www.microsoft.com/wdsi/filesubmission>

Kalıcı çözüm kod imzalama sertifikası kullanmaktır. İleride sertifika edinildiğinde Windows derlemesi dijital olarak imzalanabilir.

---

# Geliştiriciler için

Kaynak: Pardus `eta-usb-register 3.0.1` ve `eta-usb-login 0.6.1` uygulamalarının **GPL-3.0+ lisanslı Windows uyarlaması**.

Kayıt sunucusu varsayılan olarak `https://usb-register.eba.gov.tr/` adresidir ve `REGISTER_URL` ortam değişkeni ile değiştirilebilir. Tahtadaki giriş denetimi (`eta-usb-login 0.6.1` — `/api/usb-login`) aynı şekilde uygulanmıştır.

Kaynak koddan çalıştırmak için:

```bat
pip install -r requirements.txt
python src\main.py
```

---

# Windows'ta EXE oluşturma

Gerekenler:

- Windows 10 veya Windows 11, 64 bit
- [Python 3.11](https://www.python.org/downloads/)

Python kurulumu sırasında **Add python.exe to PATH** seçeneğini işaretleyin.

Ardından:

```bat
git clone https://github.com/adeministratorr/eta-usb-kaydedici-windows.git
cd eta-usb-kaydedici-windows

pip install -r requirements.txt
pip install pyinstaller

python -m PyInstaller --noconfirm --onefile --windowed --name "ETA-USB-Kaydedici" --version-file version_info.txt --icon assets/logo.ico --add-data "assets;assets" --collect-all PySide6 src/main.py
```

> **Önemli Güvenlik Notu (Sungur & Yerel Ağ):**
> Sungur filo sunucusu ile iletişimde OTP sırları ve yönetici erişim token'ı aktarılmaktadır. Bu sebeple açık/şifresiz veya güvensiz ortak Wi-Fi ağlarında kullanılmamalı, üretim ortamında mutlaka **HTTPS (TLS)** kullanılmalıdır. Token'lar yerel `sungur.ini` dosyasında Windows **DPAPI** ile şifrelenerek korunur.

> `pyinstaller` yerine `python -m PyInstaller` kullanabilirsiniz.
>
> Aynı işlemi yapar ancak `PATH` kaynaklı sorunlardan etkilenmez.

Derleme tamamlandığında dosya şu konumda oluşur:

```text
dist\ETA-USB-Kaydedici.exe
```

Uygulama tek dosya olarak çalışır. Kurulum gerekmez.

> Not: CI'da kullanılan tam derleme komutu gereksiz Qt modüllerinin çıkarılmasını da içerir (`--collect-all PySide6` kullanılmaz; UPX kullanılmaz çünkü Qt6 CFG'li DLL'lerde etkisizdir). Güncel tam komut için `.github/workflows/build-windows.yml` dosyasına bakın.

---

## "pyinstaller bulunamadı / not recognized" hatası

Önce PyInstaller'ın kurulu olup olmadığını kontrol edin:

```bat
pip show pyinstaller
```

Kurulu değilse:

```bat
pip install pyinstaller
```

PyInstaller kurulu olduğu hâlde komut bulunamıyorsa:

```bat
python -m PyInstaller --version
```

komutunu kullanın.

Bilgisayarda birden fazla Python kurulumu varsa `pip` ve `python` farklı kurulumları kullanıyor olabilir.

Bu durumda:

```bat
python -m pip install pyinstaller
python -m PyInstaller --version
```

komutlarını kullanın.

Sanal ortam (`venv`) kullanıyorsanız önce ortamı etkinleştirin, ardından PyInstaller'ı kurun.

---

## macOS notu

macOS'ta `python` yerine genellikle `python3` komutu kullanılır:

```bash
python3 -m pip install pyinstaller
python3 -m PyInstaller --version
```

Windows için kullanılacak son EXE dosyası (`--version-file`, `pywin32`) yalnızca Windows üzerinde üretilebilir.

Mac üzerinde derleme yaparsanız Windows EXE'si değil, macOS için çalıştırılabilir bir uygulama oluşur.

---

## Sorun yaşarsanız

SmartScreen uyarısı çıkarsa:

**Ek bilgi → Yine de çalıştır**

seçeneğini kullanın.

**EBA Giriş** penceresi boş geliyorsa:

```bat
pip install PySide6-Addons
```

komutunu çalıştırın.

Sorun devam ederse:

```bat
pip install --force-reinstall PySide6
```

komutuyla PySide6'yı yeniden kurabilirsiniz.

Bu durum WebEngine bileşeninin eksik olmasından kaynaklanabilir.

---

# Sürüm Geçmişi

Detaylı sürüm geçmişi ve değişiklik kayıtları için [CHANGELOG.md](CHANGELOG.md) dosyasını inceleyebilirsiniz.

---

# Lisans

**GPL-3.0+**

Pardus `eta-usb-register` ile aynı lisans kullanılır.
