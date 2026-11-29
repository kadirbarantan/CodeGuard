import { useEffect, useState } from 'react'
import { getQualityScore } from '../../services/api'
import { arayuzVar } from '../../config/testStratejileri'
import { SonucOzeti, testToplami } from './TestSonuclari'

// Özet kutuları: etkileşim kapsamı, üretilen test, olası hata, kalite skoru.
export default function SummaryCards({ report, onHatalar }) {
  const [kalite, setKalite] = useState(report.kaliteSkoru)

  // Kalite skoru sonradan gelir (mutasyon testi); bileşen kalkarsa yok say
  // Kalite skoru kaynak kod üzerinde mutasyon testiyle ölçülür; URL ile testte yoktur
  const kaliteVar = report.kaynak !== 'url'
  // Gerçek motor mutasyon testini henüz yapmıyor (kaliteDurumu: 'yok'); o zaman beklenmez
  const kaliteYok = report.kaliteDurumu === 'yok'

  useEffect(() => {
    if (!kaliteVar || kaliteYok || report.kaliteSkoru != null) return
    let iptal = false
    getQualityScore(report.runId).then((s) => {
      if (!iptal) setKalite(s.kaliteSkoru)
    })
    return () => {
      iptal = true
    }
  }, [report.runId, report.kaliteSkoru, kaliteVar, kaliteYok])

  const toplamTest = report.testSayisi.birim + report.testSayisi.arayuz
  // Özet kutusunun içindeki ölçüm alanları: çerçevesiz, hafif renkli zemin (kart içinde kart olmasın)
  const kutu = 'rounded-xl bg-soft p-4'
  const etiket = 'text-sm text-muted'

  return (
    <div className="grid flex-1 gap-3 sm:grid-cols-2">
      {arayuzVar(report.tur) && (
        <div className={kutu}>
          <p className={etiket}>Etkileşim kapsamı</p>
          <p className="mt-1 text-2xl font-semibold text-text">
            {report.etkilesim.kapsanan} / {report.etkilesim.toplam}
          </p>
        </div>
      )}
      <div className={kutu}>
        <p className={etiket}>Üretilen test</p>
        <p className="mt-1 text-2xl font-semibold text-text">{toplamTest}</p>
        <p className="text-xs text-muted">
          {!kaliteVar
            ? `${report.testSayisi.arayuz} arayüz`
            : arayuzVar(report.tur)
              ? `${report.testSayisi.birim} birim, ${report.testSayisi.arayuz} arayüz`
              : `${report.testSayisi.birim} birim`}
        </p>
        <p className="mt-0.5 text-xs">
          <SonucOzeti toplam={testToplami(report.testDosyalari)} />
        </p>
      </div>
      <button
        type="button"
        onClick={onHatalar}
        className={kutu + ' group text-left transition-colors hover:bg-bad-bg'}
      >
        <p className={etiket}>Olası hata</p>
        <p className="mt-1 flex items-baseline justify-between gap-2">
          <span className="text-2xl font-semibold text-bad-text">{report.olasiHatalar.length}</span>
          <span className="text-xs font-medium text-bad-text group-hover:underline">Hataları incele</span>
        </p>
      </button>
      {kaliteVar && (
      <div className={kutu}>
        <p className={etiket}>Kalite skoru</p>
        {kaliteYok ? (
          <>
            <p className="mt-1 text-lg font-medium text-text-2">Henüz yok</p>
            <p className="text-xs text-muted">Mutasyon testi sonraki sürümde</p>
          </>
        ) : kalite == null ? (
          <p className="mt-1 text-lg font-medium text-ai-text">Hesaplanıyor…</p>
        ) : (
          <p className="mt-1 text-2xl font-semibold text-text">%{kalite}</p>
        )}
      </div>
      )}
    </div>
  )
}
