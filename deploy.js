const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const TOKEN = process.env.VERCEL_TOKEN || '';
const TEAM_ID = null; // personal account
const PROJECT = 'tts-reader';
const API = 'https://api.vercel.com';
const HEADERS = { Authorization: `Bearer ${TOKEN}`, 'Content-Type': 'application/json' };

const PROJECT_DIR = __dirname;
const DEPLOY_FILES = [
  'api/index.py',
  'index.html',
  'manifest.json',
  'sw.js',
  'vercel.json',
  'requirements.txt',
];

async function main() {
  // Step 1: Upload files
  console.log('📤 Uploading files...');
  const fileRefs = [];
  for (const file of DEPLOY_FILES) {
    const filePath = path.join(PROJECT_DIR, file);
    if (!fs.existsSync(filePath)) {
      console.log(`  ⚠ ${file} not found, skipping`);
      continue;
    }
    const content = fs.readFileSync(filePath);
    const sha = crypto.createHash('sha1').update(content).digest('hex');

    // Upload to Vercel
    const uploadResp = await fetch(`${API}/v2/now/files`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${TOKEN}`, 'Content-Type': 'application/octet-stream', 'x-vercel-digest': sha },
      body: content,
    });

    if (!uploadResp.ok) {
      const err = await uploadResp.text();
      console.log(`  ❌ ${file}: ${uploadResp.status} ${err}`);
      continue;
    }
    console.log(`  ✓ ${file} (${content.length} bytes)`);
    fileRefs.push({ file, sha, size: content.length });
  }

  if (fileRefs.length === 0) {
    console.log('No files to deploy');
    return;
  }

  // Step 2: Create deployment
  console.log('\n🚀 Creating deployment...');
  const deployBody = {
    name: PROJECT,
    files: fileRefs,
    projectSettings: {
      framework: null,
      buildCommand: 'pip install -r requirements.txt',
      outputDirectory: null,
      installCommand: 'pip install -r requirements.txt',
    },
  };

  const deployResp = await fetch(`${API}/v13/deployments`, {
    method: 'POST',
    headers: { ...HEADERS, 'x-vercel-team-id': TEAM_ID || '' },
    body: JSON.stringify(deployBody),
  });

  const deployResult = await deployResp.json();

  if (!deployResp.ok) {
    console.log('❌ Deployment failed:', JSON.stringify(deployResult, null, 2));
    return;
  }

  console.log(`\n✅ Deployed!`);
  console.log(`🔗 https://${deployResult.url}`);

  // Step 3: Create alias (production)
  if (deployResult.id) {
    console.log('\n🌐 Setting production alias...');
    const aliasResp = await fetch(`${API}/v13/deployments/${deployResult.id}/aliases`, {
      method: 'POST',
      headers: HEADERS,
      body: JSON.stringify({
        deploymentId: deployResult.id,
        alias: `${PROJECT}.vercel.app`
      }),
    });

    if (aliasResp.ok) {
      console.log(`🔗 https://${PROJECT}.vercel.app`);
    }
  }
}

main().catch(e => {
  console.error('Error:', e.message);
  process.exit(1);
});
