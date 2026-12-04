import React, { useState } from 'react';
import { Caption, Closing, FileCard, Group, Header, Photos, TextLink, useLiveItems } from '@instinct/files';
import headerArt from './photos/header.png';

type NewsItem = { id: string; title?: string; url?: string; source?: string; date?: string; added?: string; summary?: string; why?: string; topic?: string; picked?: string };

const PAGE = 12;
const SOCIALS = [
    { label: 'Instagram', handle: '@rickinthebox', href: 'https://www.instagram.com/rickinthebox' },
    { label: 'Instagram', handle: '@storytellingrick', href: 'https://www.instagram.com/storytellingrick' },
    { label: 'Substack', handle: 'rickinthebox.substack.com', href: 'https://rickinthebox.substack.com/' },
    { label: 'YouTube', handle: '@rickoutthebox', href: 'https://youtube.com/@rickoutthebox' },
];
const stamp = (i: NewsItem) => { const t = new Date(i.date || i.added || '').getTime(); return isNaN(t) ? 0 : t; };

const TZ = 'America/Los_Angeles';

function fmtDate(iso?: string): string {
    if (!iso) return '';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    return d.toLocaleDateString('en-US', { weekday: 'short', day: 'numeric', month: 'short', timeZone: TZ });
}

function fmtUpdated(iso?: string): string {
    if (!iso) return '';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    return d.toLocaleString('en-US', { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: TZ, timeZoneName: 'short' });
}

type Filters = { q: string; topic: string; source: string; range: string };
const RANGES: Record<string, number> = { all: 0, day: 1, week: 7, month: 30 };

function matches(i: NewsItem, f: Filters): boolean {
    if (f.source !== 'all' && i.source !== f.source) return false;
    if (RANGES[f.range]) {
        const age = Date.now() - stamp(i);
        if (age > RANGES[f.range] * 86400000) return false;
    }
    const q = f.q.trim().toLowerCase();
    if (q) {
        const hay = [i.title, i.source, i.summary, i.why].filter(Boolean).join(' ').toLowerCase();
        if (!q.split(/\s+/).every(w => hay.includes(w))) return false;
    }
    return true;
}

function Story({ item }: { item: NewsItem }) {
    return <div className="news-item">
        <TextLink href={item.url || ''}>{item.title || 'Untitled'}</TextLink>
        <div className="news-meta">{[item.source, fmtDate(item.date || item.added)].filter(Boolean).join(' · ')}</div>
        {item.why ? <div className="news-why"><span className="news-why-label">Why it matters</span> {item.why}</div> : null}
        {item.summary ? <div className="news-summary">{item.summary}</div> : null}
    </div>;
}

function NewsSection({ label, items, filters }: { label: string; items: NewsItem[]; filters: Filters }) {
    const [shown, setShown] = useState(PAGE);
    const sorted = [...items].filter(i => matches(i, filters)).sort((a, b) => stamp(b) - stamp(a));
    const visible = sorted.slice(0, shown);
    return <Group label={label} heading>
        {sorted.length === 0
            ? <p className="news-empty">{items.length === 0 ? 'Nothing here yet. Stories land at the next feed refresh.' : 'No stories match these filters.'}</p>
            : <div className="news-list">{visible.map(item => <Story item={item} key={item.id} />)}</div>}
        {sorted.length > shown
            ? <button type="button" className="file-button is-compact" data-variant="secondary" onClick={() => setShown(shown + PAGE)}>Show older stories ({sorted.length - shown} more)</button>
            : null}
    </Group>;
}

function TopHistory({ items }: { items: NewsItem[] }) {
    const days: Record<string, NewsItem[]> = {};
    items.forEach(i => { const k = i.picked || 'Earlier'; (days[k] = days[k] || []).push(i); });
    const keys = Object.keys(days).sort().reverse();
    return <div className="news-hist">{keys.map(k => (
        <div key={k} className="news-hist-day">
            <div className="news-topic">{k === 'Earlier' ? k : new Date(k + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' })}</div>
            {days[k].sort((x, y) => ((x as any).rank || 9) - ((y as any).rank || 9)).map(i => (
                <div className="news-hist-item" key={i.id}>
                    <TextLink href={i.url || ''}>{i.title || 'Untitled'}</TextLink>
                    <div className="news-meta">{[i.topic, i.source].filter(Boolean).join(' · ')}</div>
                </div>))}
        </div>))}
    </div>;
}

const TOPICS = [['all', 'All'], ['cyber', 'Cyber'], ['ai', 'AI'], ['crypto', 'Crypto']];

export function App() {
    const cyber = (useLiveItems('cyber') || []) as NewsItem[];
    const ai = (useLiveItems('ai') || []) as NewsItem[];
    const crypto = (useLiveItems('crypto') || []) as NewsItem[];
    const top = (useLiveItems('top') || []) as NewsItem[];
    const meta = (useLiveItems('meta') || []) as Array<{ id: string; updated?: string }>;
    const hist = (useLiveItems('tophist') || []) as NewsItem[];
    const [showHist, setShowHist] = useState(false);
    const [f, setF] = useState<Filters>({ q: '', topic: 'all', source: 'all', range: 'all' });
    const set = (patch: Partial<Filters>) => setF({ ...f, ...patch });
    const total = cyber.length + ai.length + crypto.length;
    const updated = meta[0]?.updated;
    const sources = Array.from(new Set([...cyber, ...ai, ...crypto].map(i => i.source).filter(Boolean) as string[])).sort();
    const filtering = f.q.trim() !== '' || f.source !== 'all' || f.range !== 'all' || f.topic !== 'all';
    const count = (list: NewsItem[], key: string) => (f.topic === 'all' || f.topic === key) ? list.filter(i => matches(i, f)).length : 0;
    const found = count(cyber, 'cyber') + count(ai, 'ai') + count(crypto, 'crypto');
    return <FileCard>
        <Header title="The Box Brief"
            fact={total > 0 ? `${total} stories` : undefined}
            factKnown={total > 0}
            intro="A daily cybersecurity, AI and crypto digest. Every story comes with the why." />
        <Photos label="Site artwork" items={[{ src: headerArt, alt: 'Illustration of a lattice grid, a shield and circuit traces' }]} />
        <Caption>Illustrative artwork.</Caption>
        {top.length > 0 ? <Group label="Top 3 today" heading>
            <div className="news-list">{top.map(item => (
                <div className="news-item" key={item.id}>
                    <div className="news-topic">{item.topic}</div>
                    <TextLink href={item.url || ''}>{item.title || 'Untitled'}</TextLink>
                    <div className="news-meta">{[item.source, fmtDate(item.date)].filter(Boolean).join(' · ')}</div>
                    {item.why ? <div className="news-why">{item.why}</div> : null}
                </div>))}
            </div>
            {hist.length > 0 ? <div className="news-histbar"><button type="button" className="file-button is-compact" data-variant="secondary" aria-expanded={showHist} onClick={() => setShowHist(!showHist)}>{showHist ? 'Hide Top 3 history' : 'Top 3 history'}</button></div> : null}
            {showHist ? <TopHistory items={hist} /> : null}
        </Group> : null}
        <Group label="Search and filter" heading>
            <div className="news-controls">
                <input className="news-input" type="search" placeholder="Search headlines, sources, topics" aria-label="Search stories" value={f.q} onChange={e => set({ q: e.target.value })} />
                <div className="news-chips" role="group" aria-label="Topic">{TOPICS.map(([k, l]) => (
                    <button type="button" key={k} className="file-button is-compact" data-variant={f.topic === k ? 'primary' : 'secondary'} onClick={() => set({ topic: k })}>{l}</button>))}
                </div>
                <div className="news-selects">
                    <select className="news-input" aria-label="Source" value={f.source} onChange={e => set({ source: e.target.value })}>
                        <option value="all">All sources</option>
                        {sources.map(s => <option key={s} value={s}>{s}</option>)}
                    </select>
                    <select className="news-input" aria-label="Date" value={f.range} onChange={e => set({ range: e.target.value })}>
                        <option value="all">Any date</option>
                        <option value="day">Last 24 hours</option>
                        <option value="week">Last 7 days</option>
                        <option value="month">Last 30 days</option>
                    </select>
                </div>
                <div className="news-meta">{filtering ? `${found} of ${total} stories` : `${total} stories in the archive`}{filtering ? <> · <button type="button" className="news-reset" onClick={() => setF({ q: '', topic: 'all', source: 'all', range: 'all' })}>Clear filters</button></> : null}</div>
            </div>
        </Group>
        {(f.topic === 'all' || f.topic === 'cyber') ? <NewsSection label="Cybersecurity" items={cyber} filters={f} /> : null}
        {(f.topic === 'all' || f.topic === 'ai') ? <NewsSection label="AI" items={ai} filters={f} /> : null}
        {(f.topic === 'all' || f.topic === 'crypto') ? <NewsSection label="Cryptography" items={crypto} filters={f} /> : null}
        <Group label="Find me" heading>
            <div className="news-list">{SOCIALS.map(l => (
                <div className="news-item" key={l.href}>
                    <TextLink href={l.href}>{l.label}</TextLink>
                    <div className="news-meta">{l.handle}</div>
                </div>))}
            </div>
        </Group>
        <Closing>{updated ? `Last updated ${fmtUpdated(updated)}.` : 'Feed data loads when the page opens.'}</Closing>
    </FileCard>;
}
