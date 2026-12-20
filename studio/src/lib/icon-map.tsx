"use client";
import HiCornerDownLeft from "@hugeicons/core-free-icons/ArrowMoveDownLeftIcon";
import HiArrowDown from "@hugeicons/core-free-icons/ArrowDown01Icon";
import HiCornerDownRight from "@hugeicons/core-free-icons/ArrowMoveDownRightIcon";
import HiMoreHorizontal from "@hugeicons/core-free-icons/MoreHorizontalIcon";
import HiMoreVertical from "@hugeicons/core-free-icons/MoreVerticalIcon";
import HiFolder from "@hugeicons/core-free-icons/Folder01Icon";
import HiSliders from "@hugeicons/core-free-icons/SlidersHorizontalIcon";
import HiMinus from "@hugeicons/core-free-icons/MinusSignIcon";
import HiFile from "@hugeicons/core-free-icons/File01Icon";
import HiAlertCircle from "@hugeicons/core-free-icons/AlertCircleIcon";
import HiGripVertical from "@hugeicons/core-free-icons/DragDropVerticalIcon";
import HiFilter from "@hugeicons/core-free-icons/FilterIcon";

import {
  CornerDownLeft as UuiCornerDownLeft,
  CornerDownRight as UuiCornerDownRight,
} from "@untitledui/icons";
import { Sliders01 as UuiSliders } from "@untitledui/icons";
import { DotsHorizontal as UuiDotsHorizontal } from "@untitledui/icons";
import { DotsVertical as UuiDotsVertical } from "@untitledui/icons";
import { Folder as UuiFolder } from "@untitledui/icons";
import { Minus as UuiMinus } from "@untitledui/icons";
import { File06 as UuiFile } from "@untitledui/icons";
import { AlertCircle as UuiAlertCircle } from "@untitledui/icons";
import { DotsGrid as UuiDotsGrid, FilterLines as UuiFilterLines } from "@untitledui/icons";
import {
  ArrowElbowDownLeft as PhArrowElbowDownLeft,
  ArrowElbowDownRight as PhArrowElbowDownRight,
  Minus as PhMinus,
  File as PhFile,
  WarningCircle as PhWarningCircle,
  DotsSixVertical as PhDotsSixVertical,
  FunnelSimple as PhFunnelSimple,
} from "@phosphor-icons/react";
import { SlidersHorizontal as PhSlidersHorizontal } from "@phosphor-icons/react";
import { DotsThree as PhDotsThree } from "@phosphor-icons/react";
import { DotsThreeVertical as PhDotsThreeVertical } from "@phosphor-icons/react";
import { FolderSimple as PhFolderSimple } from "@phosphor-icons/react";
import { IconCornerDownLeft, IconCornerDownRight } from "@tabler/icons-react";
import { IconAdjustmentsHorizontal } from "@tabler/icons-react";
import { IconDots } from "@tabler/icons-react";
import { IconDotsVertical } from "@tabler/icons-react";
import { IconFolder } from "@tabler/icons-react";
import { IconMinus } from "@tabler/icons-react";
import { IconFile } from "@tabler/icons-react";
import { IconAlertCircle } from "@tabler/icons-react";
import { IconGripVertical, IconFilter } from "@tabler/icons-react";

import type { ComponentType } from "react";

// ── Lucide ──────────────────────────────────────────────────
import {
  Folder,
  MoreVertical,
  MoreHorizontal,
  SlidersHorizontal,
  CornerDownRight,
  CornerDownLeft,
  Calendar,
  ChevronRight,
  ChevronDown,
  X,
  Copy,
  Menu,
  Dot,
  Monitor,
  Sun,
  Moon,
  RectangleHorizontal,
  Circle,
  SquareLibrary,
  Columns3,
  Rows3,
  LayoutGrid,
  Clock,
  Star,
  Settings,
  Plus,
  Minus,
  File,
  CircleAlert,
  GripVertical,
  ListFilter,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ArrowDown,
  ChevronsUpDown,
  PanelLeft,
  PanelRight,
  Search,
  Loader,
  Users,
  Lock,
  Mail,
  Bell,
  Info,
  Shield,
  Palette,
  Lightbulb,
  Rocket,
  Heart,
  Paintbrush,
  Brain,
  Globe,
  User,
  ImageIcon,
  Link,
  Check,
  RotateCcw,
  Play,
  Pause,
  Pipette,
  Home,
  MessageCircle,
  Inbox,
  Pencil,
  SkipForward,
} from "lucide-react";

// ── Tabler ──────────────────────────────────────────────────
import {
  IconChevronRight,
  IconChevronDown,
  IconColorPicker,
  IconX,
  IconCopy,
  IconMenu2,
  IconPoint,
  IconDeviceDesktop,
  IconSun,
  IconMoon,
  IconSquare,
  IconCircle,
  IconLibrary,
  IconLayoutColumns,
  IconLayoutRows,
  IconLayoutGrid,
  IconClock,
  IconStar,
  IconSettings,
  IconPlus,
  IconArrowLeft,
  IconArrowRight,
  IconArrowUp,
  IconArrowDown,
  IconSearch,
  IconLoader2,
  IconUsers,
  IconLock,
  IconMail,
  IconBell,
  IconInfoCircle,
  IconShield,
  IconPalette,
  IconBulb,
  IconRocket,
  IconHeart,
  IconBrush,
  IconBrain,
  IconGlobe,
  IconUser,
  IconPhoto,
  IconLink,
  IconCheck,
  IconRotate2,
  IconPlayerPlay,
  IconPlayerPause,
  IconHome,
  IconMessageCircle,
  IconInbox,
  IconPencil,
  IconPlayerSkipForward,
} from "@tabler/icons-react";

// ── Phosphor ────────────────────────────────────────────────
import {
  CaretRight as PhCaretRight,
  CaretDown as PhCaretDown,
  Eyedropper as PhEyedropper,
  X as PhX,
  Copy as PhCopy,
  List as PhList,
  DotOutline as PhDotOutline,
  Monitor as PhMonitor,
  Sun as PhSun,
  Moon as PhMoon,
  Rectangle as PhRectangle,
  Circle as PhCircle,
  Books as PhBooks,
  Columns as PhColumns,
  Rows as PhRows,
  GridFour as PhGridFour,
  Clock as PhClock,
  Star as PhStar,
  Gear as PhGear,
  Plus as PhPlus,
  ArrowLeft as PhArrowLeft,
  ArrowRight as PhArrowRight,
  ArrowUp as PhArrowUp,
  ArrowDown as PhArrowDown,
  MagnifyingGlass as PhMagnifyingGlass,
  Spinner as PhSpinner,
  Users as PhUsers,
  Lock as PhLock,
  Envelope as PhEnvelope,
  Bell as PhBell,
  Info as PhInfo,
  Shield as PhShield,
  Palette as PhPalette,
  Lightbulb as PhLightbulb,
  Rocket as PhRocket,
  Heart as PhHeart,
  PaintBrush as PhPaintBrush,
  Brain as PhBrain,
  Globe as PhGlobe,
  User as PhUser,
  Image as PhImage,
  Link as PhLink,
  Check as PhCheck,
  ArrowCounterClockwise as PhRotateCcw,
  Play as PhPlay,
  Pause as PhPause,
  House as PhHouse,
  ChatCircle as PhChatCircle,
  Tray as PhTray,
  Pencil as PhPencil,
  SkipForward as PhSkipForward,
} from "@phosphor-icons/react";

// ── HugeIcons ───────────────────────────────────────────────
import { HugeiconsIcon } from "@hugeicons/react";
import HiChevronRight from "@hugeicons/core-free-icons/ArrowRight01Icon";
import HiChevronDown from "@hugeicons/core-free-icons/ArrowDown01Icon";
import HiDropper from "@hugeicons/core-free-icons/DropperIcon";
import HiX from "@hugeicons/core-free-icons/Cancel01Icon";
import HiCopy from "@hugeicons/core-free-icons/Copy01Icon";
import HiMenu from "@hugeicons/core-free-icons/Menu01Icon";
import HiDot from "@hugeicons/core-free-icons/CircleIcon";
import HiMonitor from "@hugeicons/core-free-icons/ComputerIcon";
import HiSun from "@hugeicons/core-free-icons/Sun01Icon";
import HiMoon from "@hugeicons/core-free-icons/Moon01Icon";
import HiRectangle from "@hugeicons/core-free-icons/DashboardCircleIcon";
import HiLibrary from "@hugeicons/core-free-icons/LibraryIcon";
import HiLayoutColumns from "@hugeicons/core-free-icons/LayoutThreeColumnIcon";
import HiLayoutRows from "@hugeicons/core-free-icons/LayoutThreeRowIcon";
import HiLayoutGrid from "@hugeicons/core-free-icons/GridViewIcon";
import HiClock from "@hugeicons/core-free-icons/Clock01Icon";
import HiStar from "@hugeicons/core-free-icons/StarIcon";
import HiSettings from "@hugeicons/core-free-icons/Settings01Icon";
import HiPlus from "@hugeicons/core-free-icons/PlusSignIcon";
import HiArrowLeft from "@hugeicons/core-free-icons/ArrowLeft01Icon";
import HiArrowRight from "@hugeicons/core-free-icons/ArrowRight01Icon";
import HiArrowUp from "@hugeicons/core-free-icons/ArrowUp01Icon";
import HiSearch from "@hugeicons/core-free-icons/Search01Icon";
import HiLoader from "@hugeicons/core-free-icons/Loading01Icon";
import HiUsers from "@hugeicons/core-free-icons/UserGroupIcon";
import HiLock from "@hugeicons/core-free-icons/LockIcon";
import HiMail from "@hugeicons/core-free-icons/Mail01Icon";
import HiBell from "@hugeicons/core-free-icons/Notification01Icon";
import HiInfo from "@hugeicons/core-free-icons/InformationCircleIcon";
import HiShield from "@hugeicons/core-free-icons/Shield01Icon";
import HiPalette from "@hugeicons/core-free-icons/PaintBrush01Icon";
import HiLightbulb from "@hugeicons/core-free-icons/BulbIcon";
import HiRocket from "@hugeicons/core-free-icons/Rocket01Icon";
import HiHeart from "@hugeicons/core-free-icons/FavouriteIcon";
import HiPaintbrush from "@hugeicons/core-free-icons/PaintBrush02Icon";
import HiBrain from "@hugeicons/core-free-icons/BrainIcon";
import HiGlobe from "@hugeicons/core-free-icons/GlobeIcon";
import HiUser from "@hugeicons/core-free-icons/UserIcon";
import HiImage from "@hugeicons/core-free-icons/Image01Icon";
import HiLink from "@hugeicons/core-free-icons/Link01Icon";
import HiCheck from "@hugeicons/core-free-icons/Tick02Icon";
import HiRotateCcw from "@hugeicons/core-free-icons/ArrowReloadHorizontalIcon";
import HiHome from "@hugeicons/core-free-icons/Home01Icon";
import HiMessage from "@hugeicons/core-free-icons/BubbleChatIcon";
import HiInbox from "@hugeicons/core-free-icons/InboxIcon";
import HiPencil from "@hugeicons/core-free-icons/PencilEdit01Icon";
import HiSkipForward from "@hugeicons/core-free-icons/NextIcon";

// ── Untitled UI ─────────────────────────────────────────────
// Aliased with a Uui prefix to keep the canonical BoringUI names readable.
import {
  Calendar as UuiCalendar,
  ChevronRight as UuiChevronRight,
  ChevronDown as UuiChevronDown,
  Dropper as UuiDropper,
  XClose as UuiX,
  Copy01 as UuiCopy,
  Menu01 as UuiMenu,
  Monitor01 as UuiMonitor,
  Sun as UuiSun,
  Moon01 as UuiMoon,
  Square as UuiSquare,
  Circle as UuiCircle,
  BookClosed as UuiBook,
  Columns03 as UuiColumns,
  Rows03 as UuiRows,
  Grid01 as UuiGrid,
  Clock as UuiClock,
  Star01 as UuiStar,
  Settings01 as UuiSettings,
  Plus as UuiPlus,
  ArrowLeft as UuiArrowLeft,
  ArrowRight as UuiArrowRight,
  ArrowUp as UuiArrowUp,
  ArrowDown as UuiArrowDown,
  SearchMd as UuiSearch,
  Loading01 as UuiLoader,
  Users01 as UuiUsers,
  Lock01 as UuiLock,
  Mail01 as UuiMail,
  Bell01 as UuiBell,
  InfoCircle as UuiInfo,
  Shield01 as UuiShield,
  Palette as UuiPalette,
  Lightbulb01 as UuiLightbulb,
  Rocket01 as UuiRocket,
  Heart as UuiHeart,
  Brush01 as UuiBrush,
  CpuChip01 as UuiCpuChip,
  Globe01 as UuiGlobe,
  User01 as UuiUser,
  Image01 as UuiImage,
  Link01 as UuiLink,
  Check as UuiCheck,
  RefreshCcw01 as UuiRotateCcw,
  Home01 as UuiHome,
  MessageCircle01 as UuiMessage,
  Inbox01 as UuiInbox,
  Pencil01 as UuiPencil,
  SkipForward as UuiSkipForward,
  LayoutLeft as UuiLayoutLeft,
  LayoutRight as UuiLayoutRight,
  ChevronSelectorVertical as UuiChevronSelectorVertical,
} from "@untitledui/icons";

// ── Types ───────────────────────────────────────────────────

export interface IconComponentProps {
  size?: number;
  strokeWidth?: number;
  className?: string;
}

export type IconComponent = ComponentType<IconComponentProps>;

export type IconLibrary = "lucide" | "tabler" | "phosphor" | "hugeicons" | "untitledui";

export type IconName =
  | "folder"
  | "more-vertical"
  | "more-horizontal"
  | "sliders-horizontal"
  | "corner-down-right"
  | "corner-down-left"
  | "calendar"
  | "chevron-right"
  | "chevron-down"
  | "x"
  | "copy"
  | "menu"
  | "dot"
  | "monitor"
  | "sun"
  | "moon"
  | "rectangle-horizontal"
  | "circle"
  | "square-library"
  | "layout-row"
  | "layout-column"
  | "layout-grid"
  | "clock"
  | "star"
  | "settings"
  | "plus"
  | "minus"
  | "file"
  | "circle-alert"
  | "grip-vertical"
  | "filter"
  | "arrow-left"
  | "arrow-right"
  | "arrow-up"
  | "arrow-down"
  | "chevrons-up-down"
  | "panel-left"
  | "panel-right"
  | "search"
  | "loader"
  | "users"
  | "lock"
  | "mail"
  | "bell"
  | "info"
  | "shield"
  | "palette"
  | "lightbulb"
  | "rocket"
  | "heart"
  | "paintbrush"
  | "brain"
  | "globe"
  | "user"
  | "image"
  | "link"
  | "check"
  | "rotate-ccw"
  | "play"
  | "pause"
  | "pipette"
  | "home"
  | "message-circle"
  | "inbox"
  | "pencil"
  | "skip-forward";

export const iconLibraryOrder: IconLibrary[] = [
  "lucide",
  "tabler",
  "phosphor",
  "hugeicons",
  "untitledui",
];

export const iconLibraryLabels: Record<IconLibrary, string> = {
  lucide: "Lucide",
  tabler: "Tabler",
  phosphor: "Phosphor",
  hugeicons: "HugeIcons",
  untitledui: "Untitled UI",
};

// ── Adapter Factories ───────────────────────────────────────

// Tabler: `strokeWidth` → `stroke` prop
function tabler(
  Icon: ComponentType<{ size?: number; stroke?: number; className?: string }>,
): IconComponent {
  return function TablerAdapter({ size, strokeWidth, className }: IconComponentProps) {
    return <Icon size={size} stroke={strokeWidth} className={className} />;
  };
}

// Phosphor: uses filled paths per weight variant, not CSS stroke.
// Map numeric strokeWidth → discrete weight prop.
type PhosphorWeight = "thin" | "light" | "regular" | "bold";
function phosphor(
  Icon: ComponentType<{ size?: number; weight?: PhosphorWeight; className?: string }>,
): IconComponent {
  return function PhosphorAdapter({ size, strokeWidth, className }: IconComponentProps) {
    const weight: PhosphorWeight = strokeWidth != null && strokeWidth >= 1.75 ? "regular" : "light";
    return <Icon size={size} weight={weight} className={className} />;
  };
}

// HugeIcons: wraps icon definition in HugeiconsIcon renderer
function hugeicons(iconDef: unknown): IconComponent {
  return function HugeIconsAdapter({ size, strokeWidth, className }: IconComponentProps) {
    return (
      <HugeiconsIcon
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        icon={iconDef as any}
        size={size}
        strokeWidth={strokeWidth}
        className={className}
      />
    );
  };
}

// Untitled UI exports standard 24px SVG components. Map the shared size prop
// to width/height while passing through the common stroke and class props.
function untitledui(
  Icon: ComponentType<{
    width?: number;
    height?: number;
    strokeWidth?: number;
    className?: string;
  }>,
): IconComponent {
  return function UntitledUiAdapter({ size = 24, strokeWidth, className }: IconComponentProps) {
    return <Icon width={size} height={size} strokeWidth={strokeWidth} className={className} />;
  };
}

// ── Icon Maps ───────────────────────────────────────────────

const lucideMap: Record<IconName, IconComponent> = {
  folder: Folder,
  "more-vertical": MoreVertical,
  "more-horizontal": MoreHorizontal,
  "sliders-horizontal": SlidersHorizontal,
  "corner-down-right": CornerDownRight,
  "corner-down-left": CornerDownLeft,

  calendar: Calendar,
  "chevron-right": ChevronRight,
  "chevron-down": ChevronDown,
  pipette: Pipette,
  x: X,
  copy: Copy,
  menu: Menu,
  dot: Dot,
  monitor: Monitor,
  sun: Sun,
  moon: Moon,
  "rectangle-horizontal": RectangleHorizontal,
  circle: Circle,
  "square-library": SquareLibrary,
  "layout-row": Columns3,
  "layout-column": Rows3,
  "layout-grid": LayoutGrid,
  clock: Clock,
  star: Star,
  settings: Settings,
  plus: Plus,
  minus: Minus,
  file: File,
  "circle-alert": CircleAlert,
  "grip-vertical": GripVertical,
  filter: ListFilter,
  "arrow-left": ArrowLeft,
  "arrow-right": ArrowRight,
  "arrow-up": ArrowUp,
  "arrow-down": ArrowDown,
  "chevrons-up-down": ChevronsUpDown,
  "panel-left": PanelLeft,
  "panel-right": PanelRight,
  search: Search,
  loader: Loader,
  users: Users,
  lock: Lock,
  mail: Mail,
  bell: Bell,
  info: Info,
  shield: Shield,
  palette: Palette,
  lightbulb: Lightbulb,
  rocket: Rocket,
  heart: Heart,
  paintbrush: Paintbrush,
  brain: Brain,
  globe: Globe,
  user: User,
  image: ImageIcon,
  link: Link,
  check: Check,
  "rotate-ccw": RotateCcw,
  play: Play,
  pause: Pause,
  home: Home,
  "message-circle": MessageCircle,
  inbox: Inbox,
  pencil: Pencil,
  "skip-forward": SkipForward,
};

const tablerMap: Record<IconName, IconComponent> = {
  folder: tabler(IconFolder),
  "more-vertical": tabler(IconDotsVertical),
  "more-horizontal": tabler(IconDots),
  "sliders-horizontal": tabler(IconAdjustmentsHorizontal),
  "corner-down-right": tabler(IconCornerDownRight),
  "corner-down-left": tabler(IconCornerDownLeft),
  calendar: Calendar,
  "chevron-right": tabler(IconChevronRight),
  "chevron-down": tabler(IconChevronDown),
  pipette: tabler(IconColorPicker),
  x: tabler(IconX),
  copy: tabler(IconCopy),
  menu: tabler(IconMenu2),
  dot: tabler(IconPoint),
  monitor: tabler(IconDeviceDesktop),
  sun: tabler(IconSun),
  moon: tabler(IconMoon),
  "rectangle-horizontal": tabler(IconSquare),
  circle: tabler(IconCircle),
  "square-library": tabler(IconLibrary),
  "layout-row": tabler(IconLayoutColumns),
  "layout-column": tabler(IconLayoutRows),
  "layout-grid": tabler(IconLayoutGrid),
  clock: tabler(IconClock),
  star: tabler(IconStar),
  settings: tabler(IconSettings),
  plus: tabler(IconPlus),
  minus: tabler(IconMinus),
  file: tabler(IconFile),
  "circle-alert": tabler(IconAlertCircle),
  "grip-vertical": tabler(IconGripVertical),
  filter: tabler(IconFilter),
  "arrow-left": tabler(IconArrowLeft),
  "arrow-right": tabler(IconArrowRight),
  "arrow-up": tabler(IconArrowUp),
  "arrow-down": tabler(IconArrowDown),
  "chevrons-up-down": tabler(IconChevronDown),
  "panel-left": tabler(IconChevronRight),
  "panel-right": tabler(IconChevronRight),
  search: tabler(IconSearch),
  loader: tabler(IconLoader2),
  users: tabler(IconUsers),
  lock: tabler(IconLock),
  mail: tabler(IconMail),
  bell: tabler(IconBell),
  info: tabler(IconInfoCircle),
  shield: tabler(IconShield),
  palette: tabler(IconPalette),
  lightbulb: tabler(IconBulb),
  rocket: tabler(IconRocket),
  heart: tabler(IconHeart),
  paintbrush: tabler(IconBrush),
  brain: tabler(IconBrain),
  globe: tabler(IconGlobe),
  user: tabler(IconUser),
  image: tabler(IconPhoto),
  link: tabler(IconLink),
  check: tabler(IconCheck),
  "rotate-ccw": tabler(IconRotate2),
  play: tabler(IconPlayerPlay),
  pause: tabler(IconPlayerPause),
  home: tabler(IconHome),
  "message-circle": tabler(IconMessageCircle),
  inbox: tabler(IconInbox),
  pencil: tabler(IconPencil),
  "skip-forward": tabler(IconPlayerSkipForward),
};

const phosphorMap: Record<IconName, IconComponent> = {
  folder: phosphor(PhFolderSimple),
  "more-vertical": phosphor(PhDotsThreeVertical),
  "more-horizontal": phosphor(PhDotsThree),
  "sliders-horizontal": phosphor(PhSlidersHorizontal),
  "corner-down-right": phosphor(PhArrowElbowDownRight),
  "corner-down-left": phosphor(PhArrowElbowDownLeft),
  calendar: Calendar,
  "chevron-right": phosphor(PhCaretRight),
  "chevron-down": phosphor(PhCaretDown),
  pipette: phosphor(PhEyedropper),
  x: phosphor(PhX),
  copy: phosphor(PhCopy),
  menu: phosphor(PhList),
  dot: phosphor(PhDotOutline),
  monitor: phosphor(PhMonitor),
  sun: phosphor(PhSun),
  moon: phosphor(PhMoon),
  "rectangle-horizontal": phosphor(PhRectangle),
  circle: phosphor(PhCircle),
  "square-library": phosphor(PhBooks),
  "layout-row": phosphor(PhColumns),
  "layout-column": phosphor(PhRows),
  "layout-grid": phosphor(PhGridFour),
  clock: phosphor(PhClock),
  star: phosphor(PhStar),
  settings: phosphor(PhGear),
  plus: phosphor(PhPlus),
  minus: phosphor(PhMinus),
  file: phosphor(PhFile),
  "circle-alert": phosphor(PhWarningCircle),
  "grip-vertical": phosphor(PhDotsSixVertical),
  filter: phosphor(PhFunnelSimple),
  "arrow-left": phosphor(PhArrowLeft),
  "arrow-right": phosphor(PhArrowRight),
  "arrow-up": phosphor(PhArrowUp),
  "arrow-down": phosphor(PhArrowDown),
  "chevrons-up-down": phosphor(PhCaretDown),
  "panel-left": phosphor(PhCaretRight),
  "panel-right": phosphor(PhCaretRight),
  search: phosphor(PhMagnifyingGlass),
  loader: phosphor(PhSpinner),
  users: phosphor(PhUsers),
  lock: phosphor(PhLock),
  mail: phosphor(PhEnvelope),
  bell: phosphor(PhBell),
  info: phosphor(PhInfo),
  shield: phosphor(PhShield),
  palette: phosphor(PhPalette),
  lightbulb: phosphor(PhLightbulb),
  rocket: phosphor(PhRocket),
  heart: phosphor(PhHeart),
  paintbrush: phosphor(PhPaintBrush),
  brain: phosphor(PhBrain),
  globe: phosphor(PhGlobe),
  user: phosphor(PhUser),
  image: phosphor(PhImage),
  link: phosphor(PhLink),
  check: phosphor(PhCheck),
  "rotate-ccw": phosphor(PhRotateCcw),
  play: phosphor(PhPlay),
  pause: phosphor(PhPause),
  home: phosphor(PhHouse),
  "message-circle": phosphor(PhChatCircle),
  inbox: phosphor(PhTray),
  pencil: phosphor(PhPencil),
  "skip-forward": phosphor(PhSkipForward),
};

const hugeiconsMap: Record<IconName, IconComponent> = {
  folder: hugeicons(HiFolder),
  "more-vertical": hugeicons(HiMoreVertical),
  "more-horizontal": hugeicons(HiMoreHorizontal),
  "sliders-horizontal": hugeicons(HiSliders),
  "corner-down-right": hugeicons(HiCornerDownRight),
  "corner-down-left": hugeicons(HiCornerDownLeft),
  calendar: Calendar,
  "chevron-right": hugeicons(HiChevronRight),
  "chevron-down": hugeicons(HiChevronDown),
  pipette: hugeicons(HiDropper),
  x: hugeicons(HiX),
  copy: hugeicons(HiCopy),
  menu: hugeicons(HiMenu),
  dot: hugeicons(HiDot),
  monitor: hugeicons(HiMonitor),
  sun: hugeicons(HiSun),
  moon: hugeicons(HiMoon),
  "rectangle-horizontal": hugeicons(HiRectangle),
  circle: hugeicons(HiDot),
  "square-library": hugeicons(HiLibrary),
  "layout-row": hugeicons(HiLayoutColumns),
  "layout-column": hugeicons(HiLayoutRows),
  "layout-grid": hugeicons(HiLayoutGrid),
  clock: hugeicons(HiClock),
  star: hugeicons(HiStar),
  settings: hugeicons(HiSettings),
  plus: hugeicons(HiPlus),
  minus: hugeicons(HiMinus),
  file: hugeicons(HiFile),
  "circle-alert": hugeicons(HiAlertCircle),
  "grip-vertical": hugeicons(HiGripVertical),
  filter: hugeicons(HiFilter),
  "arrow-left": hugeicons(HiArrowLeft),
  "arrow-right": hugeicons(HiArrowRight),
  "arrow-up": hugeicons(HiArrowUp),
  "arrow-down": hugeicons(HiArrowDown),
  "chevrons-up-down": hugeicons(HiChevronDown),
  "panel-left": hugeicons(HiChevronRight),
  "panel-right": hugeicons(HiChevronRight),
  search: hugeicons(HiSearch),
  loader: hugeicons(HiLoader),
  users: hugeicons(HiUsers),
  lock: hugeicons(HiLock),
  mail: hugeicons(HiMail),
  bell: hugeicons(HiBell),
  info: hugeicons(HiInfo),
  shield: hugeicons(HiShield),
  palette: hugeicons(HiPalette),
  lightbulb: hugeicons(HiLightbulb),
  rocket: hugeicons(HiRocket),
  heart: hugeicons(HiHeart),
  paintbrush: hugeicons(HiPaintbrush),
  brain: hugeicons(HiBrain),
  globe: hugeicons(HiGlobe),
  user: hugeicons(HiUser),
  image: hugeicons(HiImage),
  link: hugeicons(HiLink),
  check: hugeicons(HiCheck),
  "rotate-ccw": hugeicons(HiRotateCcw),
  play: Play,
  pause: Pause,
  home: hugeicons(HiHome),
  "message-circle": hugeicons(HiMessage),
  inbox: hugeicons(HiInbox),
  pencil: hugeicons(HiPencil),
  "skip-forward": hugeicons(HiSkipForward),
};

const untitleduiMap: Record<IconName, IconComponent> = {
  folder: untitledui(UuiFolder),
  "more-vertical": untitledui(UuiDotsVertical),
  "more-horizontal": untitledui(UuiDotsHorizontal),
  "sliders-horizontal": untitledui(UuiSliders),
  "corner-down-right": untitledui(UuiCornerDownRight),
  "corner-down-left": untitledui(UuiCornerDownLeft),
  calendar: untitledui(UuiCalendar),
  "chevron-right": untitledui(UuiChevronRight),
  "chevron-down": untitledui(UuiChevronDown),
  pipette: untitledui(UuiDropper),
  x: untitledui(UuiX),
  copy: untitledui(UuiCopy),
  menu: untitledui(UuiMenu),
  dot: untitledui(UuiCircle),
  monitor: untitledui(UuiMonitor),
  sun: untitledui(UuiSun),
  moon: untitledui(UuiMoon),
  "rectangle-horizontal": untitledui(UuiSquare),
  circle: untitledui(UuiCircle),
  "square-library": untitledui(UuiBook),
  "layout-row": untitledui(UuiColumns),
  "layout-column": untitledui(UuiRows),
  "layout-grid": untitledui(UuiGrid),
  clock: untitledui(UuiClock),
  star: untitledui(UuiStar),
  settings: untitledui(UuiSettings),
  plus: untitledui(UuiPlus),
  minus: untitledui(UuiMinus),
  file: untitledui(UuiFile),
  "circle-alert": untitledui(UuiAlertCircle),
  "grip-vertical": untitledui(UuiDotsGrid),
  filter: untitledui(UuiFilterLines),
  "arrow-left": untitledui(UuiArrowLeft),
  "arrow-right": untitledui(UuiArrowRight),
  "arrow-up": untitledui(UuiArrowUp),
  "arrow-down": untitledui(UuiArrowDown),
  "chevrons-up-down": untitledui(UuiChevronSelectorVertical),
  "panel-left": untitledui(UuiLayoutLeft),
  "panel-right": untitledui(UuiLayoutRight),
  search: untitledui(UuiSearch),
  loader: untitledui(UuiLoader),
  users: untitledui(UuiUsers),
  lock: untitledui(UuiLock),
  mail: untitledui(UuiMail),
  bell: untitledui(UuiBell),
  info: untitledui(UuiInfo),
  shield: untitledui(UuiShield),
  palette: untitledui(UuiPalette),
  lightbulb: untitledui(UuiLightbulb),
  rocket: untitledui(UuiRocket),
  heart: untitledui(UuiHeart),
  paintbrush: untitledui(UuiBrush),
  brain: untitledui(UuiCpuChip),
  globe: untitledui(UuiGlobe),
  user: untitledui(UuiUser),
  image: untitledui(UuiImage),
  link: untitledui(UuiLink),
  check: untitledui(UuiCheck),
  "rotate-ccw": untitledui(UuiRotateCcw),
  // The package has enclosed play/pause variants only; retain the existing
  // Lucide aliases for these two canonical BoringUI names.
  play: Play,
  pause: Pause,
  home: untitledui(UuiHome),
  "message-circle": untitledui(UuiMessage),
  inbox: untitledui(UuiInbox),
  pencil: untitledui(UuiPencil),
  "skip-forward": untitledui(UuiSkipForward),
};

// ── Unified Map ─────────────────────────────────────────────

export const iconMap: Record<IconLibrary, Record<IconName, IconComponent>> = {
  lucide: lucideMap,
  tabler: tablerMap,
  phosphor: phosphorMap,
  hugeicons: hugeiconsMap,
  untitledui: untitleduiMap,
};
