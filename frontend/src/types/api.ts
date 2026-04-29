/**
 * API 相关的类型定义
 */

// LLM 响应类型
export interface LLMResponse {
  content: string;
  status: 'success' | 'error' | 'pending';
  session_id?: string;
  tokens_used?: number;
  confidence?: number;
  error_message?: string;
  source_documents?: RetrievalResult[];
  agent_plan?: AgentPlan;
}

// 检索结果类型
export interface RetrievalResult {
  document_id: string;
  paper_id?: string;
  electrolyte_id?: string;
  section_id?: string;
  text_preview: string;
  text?: string;
  source_file: string;
  page_num?: number;
  vector_score?: number;
  keyword_score?: number;
  hybrid_score?: number;
  metadata?: Record<string, any>;
}

// 检索统计信息
export interface RetrievalStats {
  total_results: number;
  query_time_ms: number;
  avg_score: number;
  search_type: 'vector' | 'keyword' | 'hybrid';
}

// 聊天消息类型
export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  tokens_used?: number;
  source_documents?: RetrievalResult[];
  agent_plan?: AgentPlan;
}

export interface ChatSessionSummary {
  id: string;
  title: string;
  created_at?: string;
  updated_at?: string;
  message_count?: number;
}

export interface ChatSessionDetail extends ChatSessionSummary {
  messages: ChatMessage[];
}

export interface AgentPlan {
  mode: string;
  needs_retrieval: boolean;
  question_type?: string;
  use_history_for_query?: boolean;
  query_variants?: string[];
  reason?: string;
  answer_strategy?: string;
  retrieval_plan?: {
    primary_layers?: string[];
    paper_scope?: string[];
    electrolyte_scope?: string[];
    allow_detail?: boolean;
    detail_layers?: string[];
  };
  features?: {
    temperatures?: string[];
    cycles?: string[];
    materials?: string[];
    targets?: string[];
  };
}

// 上传文件响应
export interface UploadResponse {
  file_id: string;
  filename: string;
  analysis_mode?: AnalysisMode;
  status: 'success' | 'error';
  message?: string;
}

export type AnalysisMode = 'external_ai';
export type DeepSeekModelScale = 'flash' | 'pro';

export interface AppSettings {
  analysis_mode: AnalysisMode;
  external_ai_available: boolean;
  show_agent_debug: boolean;
  save_ai_debug_snapshots: boolean;
  deepseek_api_key_configured: boolean;
  deepseek_api_key_masked: string;
  using_manual_deepseek_api_key: boolean;
  deepseek_model_scale: DeepSeekModelScale;
  deepseek_model_name: string;
}

export interface AnalysisVariant {
  electrolyte?: {
    electrolyte_system?: string;
    confidence?: number;
    lithium_salt?: string[];
    solvents?: string[];
    additives?: string[];
    source?: string;
  };
  battery_structure?: Record<string, any>;
  performance_metrics?: Array<Record<string, any>>;
  formulations?: FormulaRecord[];
  summary?: string;
  paper_type?: string;
  research_objective?: string;
  electrolyte_evidence?: string[];
  formulation_summary?: string;
}

// 文档信息 (扩展)
export interface Document {
  id: string;
  title: string;
  filename?: string;
  source?: string;
  pdf_url?: string;
  upload_date?: string;
  file_size?: number;
  pages?: number;
  page_count?: number;
  status?: 'processing' | 'processed' | 'error';
  keywords?: string[];
  analysis?: {
    electrolyte?: {
      electrolyte_system?: string;
      confidence?: number;
    };
    battery_structure?: Record<string, any>;
    performance_metrics?: Array<Record<string, any>>;
    formulations?: FormulaRecord[];
  };
  analysis_variants?: {
    ai?: AnalysisVariant;
  };
  metadata?: {
    research_direction?: string[];
    material_system?: string[];
    topic_keywords?: string[];
    materials_keywords?: string[];
    performance_level?: string;
    summary?: string;
    doi?: string;
    analysis_mode?: AnalysisMode;
    paper_type?: string;
    research_objective?: string;
    electrolyte_evidence?: string[];
    formulation_summary?: string;
  };
}

export interface FormulaRecord {
  document_id?: string;
  document_title?: string;
  doi?: string;
  source_file?: string;
  name?: string;
  electrolyte_type?: string;
  electrolyte_system: string;
  lithium_salt?: string[];
  solvents?: string[];
  additives?: string[];
  ratios?: string[];
  battery_structure?: Record<string, any>;
  electrolyte_performance?: Array<Record<string, any>>;
  full_cell_performance?: Array<Record<string, any>>;
  cell_records?: Array<{
    label?: string;
    battery_structure?: Record<string, any>;
    full_cell_performance?: Array<Record<string, any>>;
  }>;
  related_sections?: Array<{
    section_id?: string;
    section_type?: string;
    section_title?: string;
    section_summary?: string;
    evidence_sentences?: string[];
  }>;
  additional_details?: string[];
  paper_summary?: string;
  paper_evaluation?: string;
  electrolyte_summary?: string;
  evaluation?: string;
  vector_text?: string;
  page_num?: number | null;
  evidence?: string;
}

export interface FormulaListResult {
  formulations: FormulaRecord[];
  total: number;
  page: number;
  page_size: number;
}

// 搜索结果类型
export interface SearchResult {
  documents: Document[];
  total: number;
  page: number;
  page_size: number;
}

// 搜索过滤条件
export interface SearchFilters {
  query: string;
  material_type?: string;
  performance_level?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  page_size?: number;
}

