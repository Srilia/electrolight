import { useI18n } from '@/i18n'
import './HelpPage.css'

function HelpPage() {
  const { dict, isEnglish } = useI18n()
  const text = dict.help

  const steps = isEnglish
    ? [
        ['Open DeepSeek Platform and sign in', 'Visit https://platform.deepseek.com/ and sign in with your DeepSeek account.'],
        ['Open the API Key page', 'Find the API Keys section in the platform dashboard.'],
        ['Create a new key', 'Generate a new key and complete any required billing or account checks if prompted.'],
        ['Copy and store the key', 'The key usually starts with sk-. Copy it immediately and keep it secure.'],
        ['Paste it into Settings', 'Return to the Settings page in electrolight and paste the key into the manual DeepSeek API Key field.'],
        ['Verify availability', 'After saving, the Settings page should show that DeepSeek is available.'],
      ]
    : [
        ['进入 DeepSeek 开放平台并登录', '打开 https://platform.deepseek.com/ ，使用你的 DeepSeek 账号登录。'],
        ['进入 API Key 页面', '在控制台中找到 API Keys 或 API 密钥管理页面。'],
        ['创建新的 Key', '生成新的密钥，如有提示先完成账户或计费相关准备。'],
        ['复制并妥善保存', '密钥通常以 sk- 开头，请在生成后第一时间复制并保管。'],
        ['回到设置页填写', '回到电解智的设置页，把密钥粘贴到手动输入 DeepSeek API Key 的输入框。'],
        ['确认是否可用', '保存后，设置页会显示 DeepSeek 已可用。'],
      ]

  const faq = isEnglish
    ? [
        ['I cannot find the API Key page', 'Make sure you are on the DeepSeek platform dashboard rather than the normal chat page.'],
        ['The key is saved but still unavailable', 'Check whether the key is complete and whether the platform account has usable quota.'],
        ['Can I share my API Key publicly?', 'No. Keep the key private and do not commit it into frontend code or public repositories.'],
      ]
    : [
        ['找不到 API Key 页面怎么办？', '请确认你进入的是 DeepSeek 开放平台，而不是普通聊天页面。'],
        ['保存后还是不可用怎么办？', '先检查密钥是否完整，是否多带了空格，再检查平台账户是否具备可用额度。'],
        ['API Key 可以公开分享吗？', '不建议。请不要把 API Key 提交到前端代码或公开仓库中。'],
      ]

  return (
    <div className="help-page">
      <div className="help-hero">
        <h1>{text.title}</h1>
        <p>{text.subtitle}</p>
      </div>

      <div className="help-card">
        <div className="help-card-header">
          <h2>{text.guide}</h2>
          <a className="help-link" href="https://platform.deepseek.com/" target="_blank" rel="noreferrer">
            {text.openPlatform}
          </a>
        </div>

        <ol className="help-steps">
          {steps.map(([title, desc]) => (
            <li key={title}>
              <strong>{title}</strong>
              <p>{desc}</p>
            </li>
          ))}
        </ol>
      </div>

      <div className="help-card">
        <div className="help-card-header">
          <h2>{text.faq}</h2>
        </div>
        <div className="help-faq">
          {faq.map(([title, desc]) => (
            <div className="help-faq-item" key={title}>
              <h3>{title}</h3>
              <p>{desc}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="help-card">
        <div className="help-card-header">
          <h2>{text.refs}</h2>
        </div>
        <ul className="help-links">
          <li><a href="https://platform.deepseek.com/" target="_blank" rel="noreferrer">DeepSeek Platform</a></li>
          <li><a href="https://api-docs.deepseek.com/zh-cn/" target="_blank" rel="noreferrer">DeepSeek API Docs</a></li>
          <li><a href="https://api-docs.deepseek.com/zh-cn/api/deepseek-api" target="_blank" rel="noreferrer">DeepSeek API Authentication</a></li>
        </ul>
      </div>
    </div>
  )
}

export default HelpPage
