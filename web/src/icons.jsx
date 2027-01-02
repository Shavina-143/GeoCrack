import {
  Activity, Anchor, ArrowLeft, ArrowRight, ArrowUpRight, AudioLines, Ban, Bell, Bot, Building2, Camera, ChartColumn, Check, ChevronDown, ChevronRight,
  CircleCheck, CircleHelp, CircleStop, Clapperboard, ClipboardList, Clock, Cloud, CloudRain, Columns3, Compass, Construction, Eye, EyeOff, FileText,
  Footprints, HandHelping, Hospital, House, HouseWifi, Hourglass, Image, Info, Landmark, LifeBuoy, Link2, List, Lock, LogOut, Map, MapPin, Megaphone,
  Menu, MessageCircle, MessageSquareText, Mic, Milestone, Mountain, Newspaper, PanelLeft, Phone, RefreshCw, Repeat2, Route, Ruler, School, Search, Send,
  Shield, ShieldCheck, Siren, SlidersHorizontal, Sun, Tornado, TriangleAlert, User, Waves, Wind, X, Zap,
  Download, KeyRound, Fingerprint, Globe, PhoneIncoming, UserX, Users, Car, Plus, Ellipsis, QrCode, Share2,
} from 'lucide-react'

/* One icon set for the whole app (Lucide). Names are ours, so a picture can be changed in one place. */
const SET = {
  activity: Activity, sea: Anchor, back: ArrowLeft, next: ArrowRight, out: ArrowUpRight, voice: AudioLines, closed: Ban, bell: Bell, bot: Bot,
  gov: Landmark, building: Building2, camera: Camera, chart: ChartColumn, check: Check, down: ChevronDown, chevron: ChevronRight, ok: CircleCheck,
  ask: CircleHelp, stop: CircleStop, demo: Clapperboard, reports: ClipboardList, clock: Clock, cloud: Cloud, rain: CloudRain, board: Columns3,
  trip: Compass, road: Construction, eye: Eye, eyeoff: EyeOff, file: FileText, walk: Footprints, assist: HandHelping, hospital: Hospital, home: House,
  signal: HouseWifi, wait: Hourglass, image: Image, info: Info, help: LifeBuoy, link: Link2, list: List, lock: Lock, signout: LogOut, map: Map,
  pin: MapPin, notice: Megaphone, menu: Menu, chat: MessageCircle, note: MessageSquareText, mic: Mic, way: Milestone, slope: Mountain, news: Newspaper,
  panel: PanelLeft, phone: Phone, refresh: RefreshCw, swap: Repeat2, route: Route, ruler: Ruler, school: School, search: Search, send: Send,
  shield: Shield, shieldok: ShieldCheck, sos: Siren, level: SlidersHorizontal, sun: Sun, cyclone: Tornado, warn: TriangleAlert, person: User,
  flood: Waves, wind: Wind, close: X, lightning: Zap, tremor: Activity,
  download: Download, key: KeyRound, sameimg: Fingerprint, web: Globe, callin: PhoneIncoming, anon: UserX, people: Users, car: Car, plus: Plus, more: Ellipsis, qr: QrCode, share: Share2,
}

export function Ic({ n, size = '1.15em', ...rest }) {
  const C = SET[n] || Info
  return <C className="ic" width={size} height={size} strokeWidth={1.9} aria-hidden="true" {...rest} />
}
