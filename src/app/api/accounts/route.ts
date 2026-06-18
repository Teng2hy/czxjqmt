import { NextRequest } from 'next/server';
import { getDb } from '@/lib/db';
import { success, error } from '@/lib/api-utils';
import { encryptApiKey, maskApiKey, validateApiKeyFormat } from '@/lib/crypto';

// GET /api/accounts - 获取账户列表
export async function GET() {
  try {
    const db = getDb();
    const { data, error: dbError } = await db.from('accounts').select('*, exchanges(name, slug)').order('created_at', { ascending: false });
    if (dbError) throw new Error(dbError.message);
    return success(data);
  } catch (e) {
    return error(`获取账户列表失败: ${e instanceof Error ? e.message : '未知错误'}`, 500);
  }
}

// POST /api/accounts - 创建账户
export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { name, exchange_id, mode, api_key, api_secret } = body;

    if (!name || !exchange_id) {
      return error('账户名称和交易所不能为空');
    }

    // 实盘默认关闭: 只允许通过显式参数开启 live 模式
    const accountMode = mode === 'live' ? 'live' : 'testnet';

    const db = getDb();
    // 验证交易所存在
    const { data: exchange, error: exError } = await db.from('exchanges').select('id').eq('id', exchange_id).single();
    if (exError || !exchange) {
      return error('指定的交易所不存在，请先添加交易所');
    }

    const { data: account, error: dbError } = await db.from('accounts').insert({
      name,
      exchange_id,
      mode: accountMode,
      is_active: true,
      balance_json: {},
    }).select();

    if (dbError) throw new Error(dbError.message);

    // 如果提供了API Key，加密存储
    if (api_key && api_secret && account?.[0]) {
      const validation = validateApiKeyFormat(api_key, api_secret);
      if (!validation.valid) {
        return error(`API Key 格式校验失败: ${validation.errors.join(', ')}`);
      }

      const { error: keyError } = await db.from('api_keys').insert({
        account_id: account[0].id,
        label: '默认密钥',
        encrypted_key: encryptApiKey(api_key),
        encrypted_secret: encryptApiKey(api_secret),
        key_mask: maskApiKey(api_key),
        is_valid: true,
      });

      if (keyError) throw new Error(keyError.message);
    }

    return success(account?.[0], 201);
  } catch (e) {
    return error(`创建账户失败: ${e instanceof Error ? e.message : '未知错误'}`);
  }
}
