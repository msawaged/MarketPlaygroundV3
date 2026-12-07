// DRAFT FOR MURAD'S LAWYER TO REVIEW. Written in plain words by the Builder (an AI), not by a lawyer; not legal advice.
// Have counsel review and edit it before real-money trading opens or the app goes into the app stores.
//
// The User Agreement (/terms) and Privacy notice (/privacy) shown in the app.
// AGREEMENT_VERSION must equal backend/v4/agreement.py VERSION (backend/v4/tests/test_agreement.py checks it).
// Changing both (e.g. to the date of the new text) asks every account to accept again at their next visit.

export const AGREEMENT_VERSION = '2026-12-06';
export const AGREEMENT_UPDATED = 'December 6, 2026';
export const CONTACT_EMAIL = 'hello.marketplayground@gmail.com';

// Each section: [heading, [paragraphs]]. Plain words on purpose.
export const AGREEMENT = [
  ['Who we are and what this is', [
    'MarketPlayground is made by MuLabs ("we", "us"). It is an education and practice tool: you write a belief about the world, it suggests stocks and options that could express it, and the market grades the idea afterwards. Practice trades use pretend money.',
    'By creating an account or using MarketPlayground you agree to this User Agreement. If you don\'t agree, please don\'t use it.',
  ]],
  ['Not investment, legal or tax advice', [
    'Nothing in MarketPlayground is investment, financial, legal, tax or accounting advice, and nothing is a recommendation or an offer to buy or sell any security. Ideas, scores, odds, charts and grades are information for learning, shown the same way to everyone, and not tailored to your finances, goals or tolerance for risk.',
    'Talk to a licensed professional before making real financial decisions.',
  ]],
  ['We are not your broker or adviser, and owe you no fiduciary duty', [
    'MuLabs and MarketPlayground are not a broker-dealer, an investment adviser, or a financial planner, and are not registered as any of these. We do not manage money for you, and we owe you no fiduciary duty.',
  ]],
  ['AI ideas can be wrong', [
    'Ideas are made by software, including AI models, from news, prices and other data that can be late, incomplete or wrong. The software can misread a belief, pick the wrong company, or be confidently mistaken. Check anything before you rely on it.',
  ]],
  ['Practice results are not real results', [
    'Practice trades, scores, backtests and track records are hypothetical. They have no real costs, no real fills, and often use hindsight. They do not predict what would happen with real money. Past results, real or practice, don\'t predict future ones.',
  ]],
  ['Trading is risky', [
    'You can lose money trading, quickly and sometimes more than you expect. Options are especially risky: an option can lose its entire value, and some option positions and short sales can lose more than you put in. Read the Characteristics and Risks of Standardized Options (from the Options Clearing Corporation) before trading options with real money.',
  ]],
  ['Your decisions are yours', [
    'You alone decide whether to make any trade, and you are responsible for your decisions and their results, including taxes.',
  ]],
  ['Real-money trading (when offered)', [
    'Real-money trading is not open to the public yet. When it is offered, it will be a paid plan, and trades will happen in your own account at a registered brokerage firm that you open and control. That firm holds your money and securities, handles your orders, and has its own terms you must accept. We never hold your money. You approve every order.',
    'Prices for paid plans will be shown before you pay anything. Using MarketPlayground with practice money is free.',
  ]],
  ['You must be 18 or older', [
    'You must be at least 18 years old (or the age of majority where you live, if higher) to create an account.',
  ]],
  ['Your account', [
    'Give us a real email address, keep your password and devices secure, and don\'t share your account. You are responsible for what happens in your account. You can delete it at any time on the Account page.',
  ]],
  ['Fair use', [
    'Don\'t break the law with MarketPlayground, try to break or overload it, get into other people\'s accounts, copy it in bulk with automated tools, or use it to mislead others (for example by passing off practice results as real ones). We may suspend or close accounts that do.',
  ]],
  ['No warranty', [
    'MarketPlayground is provided "as is" and "as available", without warranties of any kind, to the fullest extent the law allows. We don\'t promise it will be accurate, complete, timely, uninterrupted or free of errors, or that any idea will make money.',
  ]],
  ['Limited liability', [
    'To the fullest extent the law allows, MuLabs and the people behind it are not liable for any trading or investment losses, or for any indirect, incidental, special or consequential damages, arising from your use of MarketPlayground. If we are found liable anyway, our total liability is limited to the greater of what you paid us in the 12 months before the claim and $100.',
    'Some places don\'t allow some of these limits; where that\'s so, they apply only as far as the law allows.',
  ]],
  ['Changes to this agreement', [
    'We may change this agreement. When we make a change, we\'ll ask you to read and accept the new version before you continue using MarketPlayground. The date at the top shows the version in force.',
  ]],
  ['Contact', [
    `Questions: ${CONTACT_EMAIL}.`,
  ]],
];

export const PRIVACY_UPDATED = 'December 7, 2026';

export const PRIVACY = [
  ['What we collect', [
    'Your email address, the first name you choose to give, and your password (stored only as a scrambled, salted hash we can\'t read back). If you turn on Face ID / Touch ID, a public passkey (never your fingerprint or face).',
    'What you do in the app: the beliefs you write, the ideas you look at and save, your practice trades, and your answers to in-app questions. A random id for each device, so your calls follow you when you sign in. If you turn on alerts, the push address your browser gives us.',
    'If you connect a brokerage account, the connection details that brokerage gives us to place the orders you approve. We never see your brokerage password.',
  ]],
  ['How we use it', [
    'To run MarketPlayground: show your calls and portfolio on every device, grade your ideas, send the emails and alerts you ask for, keep accounts secure, and improve the ideas. Beliefs and their grades also help train the software that suggests ideas; on the public pages they appear without your name or email.',
  ]],
  ['What we don\'t do', [
    'We don\'t sell your personal information, and we don\'t show ads.',
  ]],
  ['Who helps us run it', [
    'Our servers and database are hosted by a cloud provider, emails go through an email provider, and market data comes from data providers (we send them tickers, not your personal details). The beliefs, basket goals and news searches you type are sent to an AI model provider (Anthropic, which makes Claude) to find the companies and funds they affect; we send the words you typed, not your name or email. If you connect a brokerage, your approved orders go to it.',
  ]],
  ['Your choices', [
    'You can change your name, turn alerts and emails off, and delete your account on the Account page. Deleting it removes your email, password, passkeys and any brokerage connection. The beliefs you wrote stay, no longer tied to you, because the shared learning uses them.',
  ]],
  ['On this device', [
    'The app keeps your sign-in and a device id in your browser\'s storage so you stay signed in. No advertising cookies.',
  ]],
  ['Children', [
    'MarketPlayground is for adults 18 and over. We don\'t knowingly collect information from anyone younger.',
  ]],
  ['Contact', [
    `Questions or requests: ${CONTACT_EMAIL}.`,
  ]],
];

export const PLAN_LINE = { free: 'Practice money: free.', paid: 'Real-money trading: paid plan, coming soon.' };
