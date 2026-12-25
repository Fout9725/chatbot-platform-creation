import React from 'react';
import { LucideProps } from 'lucide-react';
import {
  Activity, AlertCircle, AlertTriangle, Apple, Archive,
  ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight,
  Ban, BarChart3, Bell, Blocks, BookOpen, Bot, Boxes, Brain, Briefcase,
  Building, Building2,
  Calculator, Calendar, Camera,
  Check, CheckCircle, CheckCircle2,
  ChevronDown, ChevronLeft, ChevronRight, ChevronsUpDown, ChevronUp,
  Chrome, Circle, CircleAlert, CircleDashed, CircleDot, ClipboardPaste, Clock, Code, Code2, Compass, Copy, Cpu, CreditCard, Crown,
  Database, DollarSign, Download,
  Edit, ExternalLink, Eye, EyeOff,
  Facebook, FileCheck, FileCode, FileQuestion, Files,
  FileSpreadsheet, FileText, FileType, FileUp, Film,
  Filter, FilterX, Folder, FolderTree, Footprints, Frown,
  Gift, GitCompareArrows, Globe, GraduationCap, Grid3x3,
  Hash, Headphones, Heart, HelpCircle, History, Home,
  ImagePlus, Info, Instagram,
  Key, KeyRound,
  Landmark, Layers, LayoutDashboard, LayoutGrid, LayoutList,
  Library, LifeBuoy, Lightbulb, Link, Link2, List, ListChecks,
  Loader, Loader2, Lock, LogIn, LogOut,
  Mail, MapPin, Menu, MessageCircle, MessageCircleQuestion,
  MessageSquare, MessageSquareDashed, Minus,
  MoreHorizontal, MousePointer2, MousePointerClick, Music,
  Network,
  Package, Pause, Pencil, PenTool, Percent, PieChart,
  Play, PlayCircle, Plug, PlugZap, Plus, Power, Puzzle,
  Quote,
  Radar, Radio, Receipt, RefreshCw, Repeat, Rocket, RotateCcw,
  Save, Scan, ScanSearch, ScanText, ScrollText,
  Search, SearchX, Send, Settings, Share2,
  Shield, ShieldAlert, ShieldCheck,
  ShoppingBag, ShoppingCart, SlidersHorizontal, Smartphone,
  SortAsc, Sparkles, Star, Store, Swords,
  Tag, Target, TestTube, Timer, Trash2,
  TrendingDown, TrendingUp, Trophy,
  Undo, Unlink, Unplug, Upload,
  User, UserCheck, UserPlus, Users,
  Video,
  Wallet, Wand2, WifiOff, Workflow, Wrench,
  X, XCircle,
  Youtube,
  Zap,
} from 'lucide-react';

const ICONS: Record<string, React.FC<LucideProps>> = {
  Activity, AlertCircle, AlertTriangle, Apple, Archive,
  ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight,
  Ban, BarChart3, Bell, Blocks, BookOpen, Bot, Boxes, Brain, Briefcase,
  Building, Building2,
  Calculator, Calendar, Camera,
  Check, CheckCircle, CheckCircle2,
  ChevronDown, ChevronLeft, ChevronRight, ChevronsUpDown, ChevronUp,
  Chrome, Circle, CircleAlert, CircleDashed, CircleDot, ClipboardPaste, Clock, Code, Code2, Compass, Copy, Cpu, CreditCard, Crown,
  Database, DollarSign, Download,
  Edit, ExternalLink, Eye, EyeOff,
  Facebook, FileCheck, FileCode, FileQuestion, Files,
  FileSpreadsheet, FileText, FileType, FileUp, Film,
  Filter, FilterX, Folder, FolderTree, Footprints, Frown,
  Gift, GitCompareArrows, Globe, GraduationCap, Grid3x3,
  Hash, Headphones, Heart, HelpCircle, History, Home,
  ImagePlus, Info, Instagram,
  Key, KeyRound,
  Landmark, Layers, LayoutDashboard, LayoutGrid, LayoutList,
  Library, LifeBuoy, Lightbulb, Link, Link2, List, ListChecks,
  Loader, Loader2, Lock, LogIn, LogOut,
  Mail, MapPin, Menu, MessageCircle, MessageCircleQuestion,
  MessageSquare, MessageSquareDashed, Minus,
  MoreHorizontal, MousePointer2, MousePointerClick, Music,
  Network,
  Package, Pause, Pencil, PenTool, Percent, PieChart,
  Play, PlayCircle, Plug, PlugZap, Plus, Power, Puzzle,
  Quote,
  Radar, Radio, Receipt, RefreshCw, Repeat, Rocket, RotateCcw,
  Save, Scan, ScanSearch, ScanText, ScrollText,
  Search, SearchX, Send, Settings, Share2,
  Shield, ShieldAlert, ShieldCheck,
  ShoppingBag, ShoppingCart, SlidersHorizontal, Smartphone,
  SortAsc, Sparkles, Star, Store, Swords,
  Tag, Target, TestTube, Timer, Trash2,
  TrendingDown, TrendingUp, Trophy,
  Undo, Unlink, Unplug, Upload,
  User, UserCheck, UserPlus, Users,
  Video,
  Wallet, Wand2, WifiOff, Workflow, Wrench,
  X, XCircle,
  Youtube,
  Zap,
};

interface IconProps extends LucideProps {
  name: string;
  fallback?: string;
}

const Icon: React.FC<IconProps> = ({ name, fallback = 'CircleAlert', ...props }) => {
  const IconComponent = ICONS[name];

  if (!IconComponent) {
    const FallbackIcon = ICONS[fallback];
    if (!FallbackIcon) {
      return <span className="text-xs text-gray-400">[icon]</span>;
    }
    return <FallbackIcon {...props} />;
  }

  return <IconComponent {...props} />;
};

export default Icon;
