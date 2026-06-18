/**
 * Supabase 服务端客户端封装
 * 统一提供数据库操作能力
 */

import { getSupabaseClient } from '@/storage/database/supabase-client';

export function getDb() {
  return getSupabaseClient();
}
