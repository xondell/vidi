
const TEXT={
en:{
  navFeatures:"Features",navHow:"How it works",navInstall:"Install",navPrivacy:"Privacy",
  eyebrow:"Local-first AI video editor",
  heroTitle:'Edit long video with <span class="gradient">AI</span>, on your machine.',
  heroLead:"vidi turns long interviews and research footage into concise videos with automatic highlights, full English subtitles, separate audio support and AI summaries — while the heavy video work stays on your computer.",
  download:"Download vidi for Ubuntu",source:"View source",
  p1:"Video / audio",p1s:"Choose a video and optional separate audio track.",
  p2:"Whisper",p2s:"Speech is transcribed locally with timestamps.",
  p3:"Gemini",p3s:"Transcript is analyzed, translated and summarized.",
  p4:"FFmpeg",p4s:"Best moments are cut and subtitles are burned in.",
  p5:"Final files",p5s:"MP4, SRT, summary, transcript and edit plan.",
  whatTitle:"Everything needed to turn raw interviews into a usable story.",
  whatLead:"vidi was built for long, messy interview footage where manually finding the strongest moments takes too much time.",
  f1:"Automatic highlight selection",f1p:"AI ranks timestamped excerpts and builds a shorter, coherent edit around your project context.",
  f2:"Full English subtitles",f2p:"Every spoken part retained in the final edit can receive synchronized English subtitles, not just occasional labels.",
  f3:"Separate audio track",f3p:"Use a cleaner WAV/MP3 recording instead of camera audio and apply a synchronization offset when needed.",
  f4:"Concise AI summary",f4p:"Generate a short summary, key insights, project implications and an edit plan alongside the video.",
  f5:"Local heavy processing",f5p:"Whisper and FFmpeg run on your Ubuntu computer. Multi-gigabyte source video does not need to be uploaded to a video-processing cloud.",
  f6:"Project-aware prompts",f6p:"Tell vidi what your project is about so it can prioritize the evidence that actually matters.",
  howTitle:"A local pipeline with a simple browser interface.",
  howLead:"The interface runs at localhost. Your computer does the expensive media work; Google AI Studio receives transcript text for analysis and translation.",
  privacyTitle:"Know exactly what leaves your computer.",
  privacyLead:"Local-first does not mean zero network use. vidi is explicit about the boundary.",
  localTitle:"Stays local",localText:"Source video, source audio, Whisper processing, FFmpeg cuts and the final rendered MP4.",
  cloudTitle:"Sent to Gemini",cloudText:"Transcript text and the project prompt when you enable AI analysis/translation. The source video itself is not sent by vidi to Gemini.",
  installTitle:"Install on Ubuntu in a few commands.",
  installLead:"The archive contains the local web app, setup scripts and GPU setup helper.",
  downloadTitle:"Download vidi for Ubuntu",
  downloadText:"Small archive; AI models are downloaded only when you run the app. Requires Ubuntu, Python 3, FFmpeg and a Google AI Studio API key for Gemini features.",
  faqTitle:"FAQ",
  q1:"Does vidi upload my 7 GB video to Google?",a1:"No. The local application extracts/transcribes audio locally and sends transcript text to Gemini for analysis and translation. Video rendering stays on your machine.",
  q2:"Can I use a separate microphone recording?",a2:"Yes. You can choose a separate audio file and specify an offset if the audio recorder and camera did not start at exactly the same time.",
  q3:"Do subtitles cover the whole final video?",a3:"Yes. The current workflow creates synchronized English subtitles for every retained spoken segment in the final edit.",
  q4:"Do I need an NVIDIA GPU?",a4:"No. Whisper can fall back to CPU. An NVIDIA GPU can make transcription much faster when CUDA libraries are configured.",
  q5:"What does Gemini do?",a5:"Gemini analyzes the timestamped transcript, selects strong moments, translates subtitles and creates a concise summary. FFmpeg performs the actual video editing locally.",
  foot:"vidi · local-first AI video editing"
},
ru:{
  navFeatures:"Возможности",navHow:"Как работает",navInstall:"Установка",navPrivacy:"Приватность",
  eyebrow:"Локальный AI-видеоредактор",
  heroTitle:'Монтаж длинных видео с <span class="gradient">AI</span> — на твоём компьютере.',
  heroLead:"vidi превращает длинные интервью и исследовательские записи в короткие ролики: сам выбирает сильные моменты, делает полные английские субтитры, поддерживает отдельную аудиодорожку и пишет краткую сводку.",
  download:"Скачать vidi для Ubuntu",source:"Исходный код",
  p1:"Видео / аудио",p1s:"Выбираешь видео и при желании отдельную дорожку звука.",
  p2:"Whisper",p2s:"Речь локально превращается в транскрипт с таймкодами.",
  p3:"Gemini",p3s:"Текст анализируется, переводится и суммируется.",
  p4:"FFmpeg",p4s:"Лучшие моменты нарезаются, субтитры встраиваются.",
  p5:"Результат",p5s:"MP4, SRT, summary, transcript и edit plan.",
  whatTitle:"Всё необходимое, чтобы превратить сырое интервью в понятную историю.",
  whatLead:"vidi создан для длинных и неструктурированных интервью, где вручную искать лучшие фрагменты слишком долго.",
  f1:"Автоматический отбор моментов",f1p:"AI оценивает фрагменты с таймкодами и собирает короткую версию вокруг контекста твоего проекта.",
  f2:"Полные английские субтитры",f2p:"Английские субтитры синхронизируются со всей речью, которая осталась в финальном ролике.",
  f3:"Отдельная аудиодорожка",f3p:"Можно использовать качественную WAV/MP3 запись вместо звука камеры и задать смещение синхронизации.",
  f4:"Краткая AI-сводка",f4p:"Вместе с видео создаются summary, ключевые выводы, рекомендации для проекта и монтажный план.",
  f5:"Тяжёлая обработка локально",f5p:"Whisper и FFmpeg работают на Ubuntu-компьютере. Многогигабайтное исходное видео не нужно грузить в облачный видеоредактор.",
  f6:"Контекст проекта",f6p:"Опиши свой проект — vidi будет искать именно те доказательства и мысли, которые для него важны.",
  howTitle:"Локальный pipeline с простым веб-интерфейсом.",
  howLead:"Интерфейс открывается через localhost. Компьютер делает тяжёлую обработку, а Google AI Studio получает текст транскрипта для анализа и перевода.",
  privacyTitle:"Понятная граница приватности.",
  privacyLead:"Local-first не означает полное отсутствие интернета — vidi явно показывает, какие данные куда идут.",
  localTitle:"Остаётся локально",localText:"Исходное видео, аудио, Whisper, FFmpeg-нарезка и финальный MP4.",
  cloudTitle:"Отправляется Gemini",cloudText:"Текст транскрипта и prompt проекта для анализа/перевода. Сам исходный видеофайл vidi в Gemini не отправляет.",
  installTitle:"Установка на Ubuntu за несколько команд.",
  installLead:"В архиве есть локальное веб-приложение, setup-скрипты и отдельный helper для NVIDIA.",
  downloadTitle:"Скачать vidi для Ubuntu",
  downloadText:"Архив маленький; AI-модели загружаются при первом запуске. Нужны Ubuntu, Python 3, FFmpeg и Google AI Studio API key для Gemini-функций.",
  faqTitle:"FAQ",
  q1:"vidi загрузит мой 7-ГБ ролик в Google?",a1:"Нет. Приложение локально извлекает и распознаёт речь, а в Gemini отправляет текст транскрипта для анализа и перевода. Монтаж видео остаётся на твоём компьютере.",
  q2:"Можно использовать отдельную запись с микрофона?",a2:"Да. Можно выбрать отдельный аудиофайл и указать offset, если камера и рекордер стартовали не одновременно.",
  q3:"Субтитры будут на всём финальном ролике?",a3:"Да. Текущая версия создаёт синхронизированные английские субтитры для всей речи, которая остаётся в итоговом монтаже.",
  q4:"Нужна NVIDIA?",a4:"Нет. Whisper умеет работать на CPU. NVIDIA просто значительно ускоряет распознавание при настроенных CUDA-библиотеках.",
  q5:"Что делает Gemini?",a5:"Gemini анализирует транскрипт с таймкодами, выбирает сильные моменты, переводит субтитры и пишет краткую сводку. Сам монтаж выполняет FFmpeg локально.",
  foot:"vidi · local-first AI video editing"
}}
function setLang(lang){
  localStorage.setItem("vidi-lang",lang)
  document.documentElement.lang=lang
  document.querySelectorAll("[data-i18n]").forEach(el=>{
    const k=el.dataset.i18n
    if(TEXT[lang][k]!==undefined) el.innerHTML=TEXT[lang][k]
  })
  document.querySelectorAll(".lang button").forEach(b=>b.classList.toggle("active",b.dataset.lang===lang))
}
document.querySelectorAll(".lang button").forEach(b=>b.addEventListener("click",()=>setLang(b.dataset.lang)))
setLang(localStorage.getItem("vidi-lang")||"en")

const cfg=window.VIDI_CONFIG||{}
document.querySelectorAll("[data-download]").forEach(a=>a.href=cfg.downloadUrl||"./downloads/vidi-ubuntu.zip")
document.querySelectorAll("[data-repo]").forEach(a=>a.href=cfg.repoUrl||"https://github.com/")
fetch(cfg.downloadUrl||"./downloads/vidi-ubuntu.zip",{method:"HEAD"}).then(r=>{
  const n=Number(r.headers.get("content-length")||0)
  if(n){document.querySelectorAll("[data-size]").forEach(el=>el.textContent=(n/1024).toFixed(0)+" KB")}
}).catch(()=>{})
