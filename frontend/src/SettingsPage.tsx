import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import type { Bootstrap } from '../shared/types';

export type ShopProfile = { name: string; gstin: string; phone: string; address: string };

const shopProfile = (boot: Bootstrap | null): ShopProfile => ({
  name: boot?.shop.name || '',
  gstin: boot?.shop.gstin || '',
  phone: boot?.shop.phone || '',
  address: boot?.shop.address || '',
});

function Switch({ on, label, onToggle }: { on: boolean; label: string; onToggle: () => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      className={`mini-switch ${on ? 'on' : ''}`}
      onClick={onToggle}
    >
      <span aria-hidden="true" />
    </button>
  );
}

function SettingRow({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <div className="setting-row">
      <div className="setting-copy">
        <b>{title}</b>
        {description && <small>{description}</small>}
      </div>
      {children}
    </div>
  );
}

export default function SettingsPage({ en, theme, boot, health, busy, shopGst, voiceEnabled, onLanguage, onTheme, onVoice, onGst, onSaveShop, onSignOut, onDeleteAccount }: {
  en: boolean;
  theme: 'dark' | 'light';
  boot: Bootstrap | null;
  health: any;
  busy: boolean;
  shopGst: boolean;
  voiceEnabled: boolean;
  onLanguage: (next: boolean) => void;
  onTheme: (next: 'dark' | 'light') => void;
  onVoice: (next: boolean) => void;
  onGst: () => void;
  onSaveShop: (profile: ShopProfile) => Promise<void>;
  onSignOut: () => void;
  onDeleteAccount: () => void;
}) {
  const t = (te: string, english: string) => (en ? english : te);
  const [profile, setProfile] = useState<ShopProfile>(() => shopProfile(boot));
  const [saving, setSaving] = useState(false);
  const [note, setNote] = useState('');
  const saved = shopProfile(boot);
  const dirty = (Object.keys(saved) as (keyof ShopProfile)[]).some(key => (profile[key] || '').trim() !== (saved[key] || '').trim());

  useEffect(() => {
    setProfile(shopProfile(boot));
  }, [boot?.shop.name, boot?.shop.gstin, boot?.shop.phone, boot?.shop.address]);

  const change = (key: keyof ShopProfile) => (value: string) => {
    setProfile(current => ({ ...current, [key]: value }));
    setNote('');
  };

  const save = async () => {
    if (saving) return;
    if (!profile.name.trim()) {
      setNote(t('దుకాణం పేరు నమోదు చేయండి', 'Enter the shop name'));
      return;
    }
    setSaving(true);
    setNote('');
    try {
      await onSaveShop({
        name: profile.name.trim(),
        gstin: profile.gstin.trim(),
        phone: profile.phone.trim(),
        address: profile.address.trim(),
      });
      setNote(t('సేవ్ అయింది ✓', 'Saved ✓'));
    } catch (error: any) {
      setNote(error?.message || t('సేవ్ చేయలేకపోయాం', 'Could not save'));
    } finally {
      setSaving(false);
    }
  };

  const tts = Boolean(boot?.tts);

  return (
    <div className="settings-page">
      <div className="page-title">
        <p className="eyebrow">{t('దుకాణ ప్రొఫైల్', 'Shop profile')}</p>
        <h1>{t('సెట్టింగ్స్', 'Settings')}</h1>
        <p className="settings-lead">
          {t('మీ దుకాణం వివరాలు, బిల్లుల నియమాలు మరియు యాప్ ప్రాధాన్యతలు ఇక్కడ మార్చుకోండి.',
            'Change your shop details, bill rules and app preferences here.')}
        </p>
      </div>

      <section className="card settings-section" aria-labelledby="settings-shop">
        <div className="settings-head">
          <h2 id="settings-shop">{t('దుకాణ వివరాలు', 'Shop details')}</h2>
          <p>{t('ఇవి ప్రతి బిల్లు, ఇమేజ్, PDF మరియు WhatsApp సందేశంలో కనిపిస్తాయి.',
            'These appear on every bill, image, PDF and WhatsApp message.')}</p>
        </div>
        <div className="settings-grid">
          <label className="wide">
            {t('దుకాణం పేరు', 'Shop name')}
            <input value={profile.name} onChange={event => change('name')(event.target.value)} autoComplete="organization" />
          </label>
          <label>
            {t('దుకాణం ఫోన్', 'Shop phone')}
            <input type="tel" value={profile.phone} onChange={event => change('phone')(event.target.value)} placeholder="98765 43210" autoComplete="tel" />
          </label>
          <label>
            {t('GSTIN (ఐచ్ఛికం)', 'GSTIN (optional)')}
            <input value={profile.gstin} onChange={event => change('gstin')(event.target.value)} placeholder="GSTIN" autoComplete="off" />
          </label>
          <label className="wide">
            {t('దుకాణ చిరునామా', 'Shop address')}
            <input value={profile.address} onChange={event => change('address')(event.target.value)} placeholder={t('గ్రామం, పట్టణం', 'Village, town')} autoComplete="street-address" />
          </label>
        </div>
        <div className="settings-actions">
          <button className="primary" disabled={busy || saving || !dirty} onClick={() => { void save(); }}>
            {saving ? t('సేవ్ అవుతోంది…', 'Saving…') : t('వివరాలు సేవ్ చేయండి', 'Save details')}
          </button>
          {note && <span className="settings-note" role="status">{note}</span>}
        </div>
      </section>

      <section className="card settings-section" aria-labelledby="settings-bills">
        <div className="settings-head">
          <h2 id="settings-bills">{t('బిల్లులు & GST', 'Bills & GST')}</h2>
          <p>{t('బిల్లులో ఏమి చూపించాలో ఇక్కడ నిర్ణయించండి.', 'Choose what your bills show.')}</p>
        </div>
        <SettingRow
          title={t('బిల్లుల్లో GST', 'GST on bills')}
          description={t('ఆఫ్ చేస్తే ముద్రించిన బిల్లులు, ఇమేజ్, PDF, WhatsApp లింకుల్లో GST కనిపించదు.',
            'When off, GST stays out of printed bills, images, PDFs and WhatsApp messages.')}
        >
          <Switch on={shopGst} label={t('బిల్లుల్లో GST', 'GST on bills')} onToggle={onGst} />
        </SettingRow>
        <p className="settings-hint">
          {profile.gstin.trim()
            ? `${t('GSTIN', 'GSTIN')}: ${profile.gstin.trim()}`
            : t('GST నంబర్ లేకపోతే పైన GSTIN ఖాళీగా ఉంచండి.', 'No GST number? Leave GSTIN empty above.')}
        </p>
      </section>

      <section className="card settings-section" aria-labelledby="settings-app">
        <div className="settings-head">
          <h2 id="settings-app">{t('యాప్ ప్రాధాన్యతలు', 'App preferences')}</h2>
          <p>{t('ఈ ఫోన్‌కు మాత్రమే వర్తిస్తాయి.', 'These apply to this device only.')}</p>
        </div>
        <SettingRow title={t('భాష', 'Language')} description={t('బిల్లులు మరియు సందేశాల భాష.', 'Language for bills and messages.')}>
          <div className="segmented" role="group" aria-label={t('భాష', 'Language')}>
            <button type="button" className={!en ? 'active' : ''} aria-pressed={!en} onClick={() => onLanguage(false)}>తెలుగు</button>
            <button type="button" className={en ? 'active' : ''} aria-pressed={en} onClick={() => onLanguage(true)}>English</button>
          </div>
        </SettingRow>
        <SettingRow title={t('థీమ్', 'Theme')} description={t('చీకటి లేదా వెలుతురు రూపం.', 'Dark or light appearance.')}>
          <div className="segmented" role="group" aria-label={t('థీమ్', 'Theme')}>
            <button type="button" className={theme === 'dark' ? 'active' : ''} aria-pressed={theme === 'dark'} onClick={() => onTheme('dark')}>{t('చీకటి', 'Dark')}</button>
            <button type="button" className={theme === 'light' ? 'active' : ''} aria-pressed={theme === 'light'} onClick={() => onTheme('light')}>{t('వెలుతురు', 'Light')}</button>
          </div>
        </SettingRow>
        <SettingRow
          title={t('వాయిస్ సమాధానాలు', 'Voice replies')}
          description={tts
            ? t('Sarvam Bulbul ద్వారా సమాధానాలు వినండి.', 'Hear replies with Sarvam Bulbul.')
            : t('వాయిస్ సమాధానాల కోసం సర్వర్‌లో SARVAM_API_KEY అవసరం.', 'The server needs SARVAM_API_KEY for voice replies.')}
        >
          <Switch on={voiceEnabled} label={t('వాయిస్ సమాధానాలు', 'Voice replies')} onToggle={() => onVoice(!voiceEnabled)} />
        </SettingRow>
      </section>

      <section className="card settings-section" aria-labelledby="settings-connection">
        <div className="settings-head">
          <h2 id="settings-connection">{t('కనెక్షన్ & నిల్వ', 'Connection & storage')}</h2>
          <p>{t('రికార్డులు ఎక్కడ నిల్వ అవుతున్నాయో చూడండి.', 'See where your records are stored.')}</p>
        </div>
        <div className="settings-status">
          <div>
            <small>{t('నిల్వ', 'Storage')}</small>
            <b>{boot?.storeLabel || t('పరిశీలిస్తోంది…', 'Checking…')}</b>
          </div>
          <div>
            <small>{t('వాయిస్ పార్సర్', 'Bill parser')}</small>
            <b>{health?.ai ? t('Nebius AI సెటప్', 'Nebius AI configured') : t('స్థానిక parser', 'Local parser')}</b>
          </div>
        </div>
        <p className="settings-hint">
          {t('రికార్డులు సర్వర్‌లో నిల్వ అవుతాయి. MongoDB Atlas కనెక్ట్ అయితే అన్ని పరికరాల్లో అందుబాటులో ఉంటాయి.',
            'Records are stored on the server. With MongoDB Atlas, they are available across devices.')}
        </p>
        {boot?.warning && <p className="settings-warning">{boot.warning}</p>}
      </section>

      <section className="card settings-section" aria-labelledby="settings-account">
        <div className="settings-head">
          <h2 id="settings-account">{t('ఖాతా', 'Account')}</h2>
          <p>{t('లాగ్ అవుట్ చేయండి లేదా ఖాతాను తొలగించండి.', 'Sign out or remove this account.')}</p>
        </div>
        <button className="secondary full" onClick={onSignOut}>{t('లాగ్ అవుట్', 'Sign out')}</button>
        <div className="settings-danger">
          <p>{t('ఖాతా మరియు దానికి సంబంధించిన రికార్డులన్నిటినీ శాశ్వతంగా తొలగిస్తుంది.',
            'Permanently deletes the account and all records that belong to it.')}</p>
          <button className="danger full" disabled={busy} onClick={onDeleteAccount}>
            {busy ? t('ఖాతా తొలగిస్తోంది…', 'Deleting account…') : t('ఖాతాను తొలగించండి', 'Delete account')}
          </button>
        </div>
        <p className="disclaimer">{t('రికార్డులు పన్ను దాఖలాకు ఉపయోగపడతాయి; ఇది అధికారిక రిటర్న్ కాదు.',
          'Records for tax filing, not an official return.')}</p>
      </section>
    </div>
  );
}
